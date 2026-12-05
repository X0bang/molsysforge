"""jobs forget removes only a task's index records; task data is never touched."""

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from molsysforge.cli import main
from molsysforge.locales.i18n import set_language
from molsysforge.store import tasks
from molsysforge.store.auth import ToolError, atomic_json
from molsysforge.store.discovery import relink
from molsysforge.store.lifecycle import forget
from molsysforge.store.paths import read_value
from molsysforge.store.workers import claim
import test_single_directory as fixtures


class ForgetTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SingleDirectoryTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.base, self.root, self.run = self.fixture.fixture.root, self.fixture.root, self.fixture.run
        self.primary, self.legacy = self.base/'index', self.base/'legacy-config'
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.addCleanup(set_language)
        self.stack.enter_context(patch('molsysforge.store.tasks._registries', return_value=(self.primary,self.legacy)))
        self.stack.enter_context(patch('pathlib.Path.cwd', return_value=self.base))
        self.stack.enter_context(patch('requests.Session.request', side_effect=AssertionError('No cleanup network')))
        self.legacy.mkdir()
        (self.legacy/'session.token').write_text('TOKEN_SECRET')
        (self.legacy/'session.cookies.json').write_text('COOKIE_SECRET')

    def data(self):
        return {str(p.relative_to(self.root)):p.read_bytes() for p in self.root.rglob('*')
                if p.is_file() and p.name not in ('run.lock','.lock')}

    def indexes(self):
        return {str(p):p.read_bytes() for registry in (self.primary,self.legacy) for p in registry.rglob('*') if p.is_file()}

    def call(self,args,*,tty=False,language='en'):
        output,errors=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors), patch.object(output,'isatty',return_value=tty):
            code=main(['--lang',language,*args])
        return code,output.getvalue(),errors.getvalue()

    def test_default_and_explicit_dry_run_are_readonly_and_bilingual(self):
        before, data = self.indexes(), self.data()
        for language,text in (('zh','尚未执行'),('en','not executed')):
            for options in ([],['--dry-run']):
                code,output,errors=self.call(['jobs','forget','receptor-a',*options],tty=True,language=language)
                self.assertEqual(code,0,errors)
                self.assertIn(text,output)
                self.assertIn('--yes',output)
                self.assertEqual(before,self.indexes())
                self.assertEqual(data,self.data())
        self.assertFalse((self.run/'run.lock').exists())

    def test_yes_removes_only_matching_indexes_and_preserves_every_task_and_session_byte(self):
        record=read_value(self.primary/'names/receptor-a.json')
        atomic_json(self.legacy/'names/receptor-a.json',record)
        atomic_json(self.legacy/'run-history/old.json',record)
        atomic_json(self.legacy/'latest-run.json',record)
        other={**record,'name':'other','task_id':'f'*32}
        atomic_json(self.primary/'names/other.json',other)
        unrelated=(self.primary/'names/other.json').read_bytes()
        before=self.data()
        result=forget('receptor-a',yes=True)
        self.assertEqual(result['state'],'forgotten')
        self.assertNotIn('backup_directories',result)
        self.assertEqual(before,self.data())
        self.assertEqual((self.legacy/'session.token').read_text(),'TOKEN_SECRET')
        self.assertEqual((self.legacy/'session.cookies.json').read_text(),'COOKIE_SECRET')
        self.assertEqual((self.primary/'names/other.json').read_bytes(),unrelated)
        self.assertFalse((self.primary/'names/receptor-a.json').exists())
        self.assertFalse((self.legacy/'names/receptor-a.json').exists())
        self.assertEqual(tasks.list_records(),[])
        self.assertFalse(any(registry.joinpath('forgotten').exists() for registry in (self.primary,self.legacy)))
        self.assertNotIn('SECRET',json.dumps(result))

    def test_active_worker_and_unknown_or_queued_submissions_are_never_hidden(self):
        before=self.indexes()
        fd=claim(self.run)
        try:
            with self.assertRaises(ToolError) as error: forget('receptor-a',yes=True)
            self.assertEqual(error.exception.key,'cleanup.running')
        finally: os.close(fd)
        original=read_value(self.run/'full-run.json')
        remote=read_value(self.run/'bilayer/run.json')
        for state in ('submitting','submission_unknown','pending','running'):
            atomic_json(self.run/'full-run.json',{**original,'state':state})
            atomic_json(self.run/'bilayer/run.json',{**remote,'state':state})
            with self.assertRaises(ToolError) as error: forget('receptor-a',yes=True)
            self.assertEqual(error.exception.key,'cleanup.uncertain' if state in ('submitting','submission_unknown') else 'cleanup.remote_active')
            self.assertEqual(before,self.indexes())

    def test_unreadable_intent_and_symlinked_index_do_not_change_any_records(self):
        before=self.indexes()
        intent=self.run/'bilayer/submit.intent.json'
        intent.write_text('invalid JSON TOKEN_SECRET')
        with self.assertRaises(ToolError) as error: forget('receptor-a',yes=True)
        self.assertEqual(error.exception.key,'cleanup.uncertain')
        self.assertEqual(before,self.indexes())
        intent.rename(intent.with_suffix('.retained'))
        names=self.primary/'names'
        names.rename(self.primary/'original-names')
        names.symlink_to(self.primary/'original-names',target_is_directory=True)
        with self.assertRaises(ToolError) as error: forget('receptor-a',yes=True)
        self.assertEqual(error.exception.key,'cleanup.unsafe_index')
        self.assertTrue((self.primary/'original-names/receptor-a.json').is_file())

    def test_name_and_history_writer_share_one_real_cross_process_critical_section(self):
        ready, release = self.base/'writer-ready', self.base/'writer-release'
        code = '''
import sys,time
from pathlib import Path
from molsysforge.store import tasks
directory,index,ready,release=map(Path,sys.argv[1:])
tasks._registry=lambda:index
tasks._registries=lambda:(index,)
original=tasks._publish_run
def held(registry,record):
    ready.touch()
    deadline=time.monotonic()+10
    while not release.exists():
        if time.monotonic()>deadline: raise AssertionError('test release missing')
        time.sleep(.02)
    return original(registry,record)
tasks._publish_run=held
tasks.assign_name(directory,'receptor-a')
'''
        environment=dict(os.environ)
        environment['PYTHONPATH']=str(Path(tasks.__file__).resolve().parents[2])+os.pathsep+environment.get('PYTHONPATH','')
        process=subprocess.Popen([sys.executable,'-c',code,str(self.run),str(self.primary),str(ready),str(release)],
                                 env=environment,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+8
            while not ready.exists() and process.poll() is None and time.monotonic()<deadline:
                time.sleep(.02)
            self.assertTrue(ready.exists())
            # The index lock now queues briefly; keep the wait short so this
            # still proves that the two writers never overlap.
            from molsysforge.store import locking
            with patch.object(locking,'INDEX_LOCK_WAIT',0.2), self.assertRaises(ToolError) as error:
                forget('receptor-a',yes=True)
            self.assertEqual(error.exception.category,'lock_busy')
            release.touch()
            self.assertEqual(process.wait(timeout=10),0)
        finally:
            release.touch()
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
        result=forget('receptor-a',yes=True)
        self.assertGreaterEqual(result['index_records'],3)
        self.assertEqual(tasks.list_records(),[])

    def test_saved_unknown_recovery_is_not_hidden_even_without_an_intent_file(self):
        atomic_json(self.run/'recovery.json',{'active':True,'error':{'category':'submission_unknown'}})
        with self.assertRaises(ToolError) as error: forget('receptor-a',yes=True)
        self.assertEqual(error.exception.key,'cleanup.uncertain')
        self.assertTrue((self.primary/'names/receptor-a.json').exists())

    def test_unrelated_malformed_directory_field_is_preserved_not_rendered_or_archived(self):
        invalid=self.primary/'run-history/invalid-directory.json'
        atomic_json(invalid,{'directory':[],'body':'BODY_SECRET'})
        before=invalid.read_bytes()
        result=forget('receptor-a',yes=True)
        self.assertEqual(before,invalid.read_bytes())
        self.assertNotIn('BODY_SECRET',json.dumps(result))

    def test_submission_state_is_rechecked_under_the_task_lock(self):
        original=read_value(self.run/'full-run.json')
        remote=read_value(self.run/'bilayer/run.json')
        before=self.indexes()
        from molsysforge.store import locking
        real=locking.run_lock
        @contextlib.contextmanager
        def changed(directory):
            with real(directory):
                atomic_json(self.run/'full-run.json',{**original,'state':'pending'})
                atomic_json(self.run/'bilayer/run.json',{**remote,'state':'pending'})
                yield
        with patch('molsysforge.store.lifecycle.run_lock',side_effect=changed), self.assertRaises(ToolError) as error:
            forget('receptor-a',yes=True)
        self.assertEqual(error.exception.key,'cleanup.remote_active')
        for path,data in before.items(): self.assertEqual(Path(path).read_bytes(),data)

    def test_a_task_whose_directory_is_gone_is_forgotten_by_name(self):
        original=self.data()
        retained=self.base/'.retained-task'
        self.root.rename(retained)
        old=self.root
        self.root,self.run=retained,retained/'.charmm-gui'
        before=self.indexes()
        for language,text in (('en','cannot be checked'),('zh','无法核对')):
            code,output,error=self.call(['jobs','forget','receptor-a'],tty=True,language=language)
            self.assertEqual(code,0,error)
            self.assertIn(text,output)
            self.assertEqual(before,self.indexes())
        code,output,error=self.call(['jobs','forget','receptor-a','--yes','--json'])
        self.assertEqual(code,0,error)
        self.assertTrue(json.loads(output)['missing_directory'])
        self.assertFalse(old.exists())
        self.assertEqual(original,self.data())
        self.assertEqual(tasks.list_records(),[])
        code,_,_=self.call(['jobs','forget','unregistered-task','--yes'])
        self.assertEqual(code,2)

    def test_relink_refuses_a_foreign_identity_or_a_reused_name(self):
        job=read_value(self.run/'job.json')
        original=dict(job)
        job['task_id']='f'*32
        atomic_json(self.run/'job.json',job)
        with self.assertRaises(ToolError): relink('receptor-a',self.root)
        atomic_json(self.run/'job.json',original)
        foreign={'name':'receptor-a','task_id':'f'*32,'directory':str(self.base/'other/.charmm-gui')}
        atomic_json(self.primary/'names/receptor-a.json',foreign)
        before=(self.primary/'names/receptor-a.json').read_bytes()
        with self.assertRaises(ToolError): relink('receptor-a',self.root)
        self.assertEqual((self.primary/'names/receptor-a.json').read_bytes(),before)


if __name__=='__main__':
    unittest.main()
