"""Removing one task from the local index. Never touches task data or HTTP."""

from contextlib import ExitStack
from pathlib import Path
import re
import shlex

from . import tasks
from .auth import ToolError
from .discovery import task_id
from .layout import task_root
from .locking import index_lock, run_lock
from .paths import origin
from .workers import metadata
from .json_records import read_object as _record


def _error(key, directory, **params):
    return ToolError(key='cleanup.' + key, params=params,
                     next_step=shlex.join(['molsysforge', 'jobs', 'status', str(task_root(directory))]))


def _registries():
    return sorted({Path(path).expanduser().resolve() for path in tasks._registries()})


def _safe_to_forget(directory, *, check_process=True):
    if check_process and metadata(directory)['running']:
        raise _error('running', directory)
    full = tasks._read_json(directory / 'full-run.json')
    if full.get('schema_version') != 2:
        raise _error('not_task', directory, path=str(task_root(directory)))
    intents = [directory / 'preparation/web-run.json', *directory.rglob('*.intent.json')]
    try:
        if any((directory / folder).is_symlink() for folder in ('preparation', 'bilayer')):
            raise ValueError
        unknown = (full.get('state') in ('submitting', 'submission_unknown', 'upload_submitting')
                   or full.get('execution_state') == 'submission_unknown')
        for path in intents:
            if path.exists() or path.is_symlink():
                value, _ = _record(path)
                unknown |= value.get('state') in ('submitting', 'submission_unknown', 'upload_submitting')
        remote = tasks._read_json(directory / 'bilayer/run.json') if (directory / 'bilayer/run.json').exists() else {}
        unknown |= remote.get('state') in ('submitting', 'submission_unknown')
        if full.get('build_job_id') and remote.get('job_id') and full['build_job_id'] != remote['job_id']:
            unknown = True
        recovery = directory / 'recovery.json'
        if recovery.exists() or recovery.is_symlink():
            saved, _ = _record(recovery)
            if saved.get('active') is True:
                error = saved.get('error', {})
                if not isinstance(error, dict):
                    raise ValueError
                unknown |= error.get('category') == 'submission_unknown'
    except (OSError, ValueError, ToolError):
        unknown = True
        remote = {}
    if unknown:
        raise _error('uncertain', directory)
    finished = {'done', 'downloaded_unverified', 'ligands_present', 'validation_failed', 'validated',
                'complete', 'completed', 'remote_error', 'preparation_failed'}
    if (remote.get('state') in ('submitted', 'pending', 'running', 'archive_preparing', 'downloading')
            or (full.get('build_job_id') or remote.get('job_id'))
            and full.get('state') not in finished and remote.get('state') not in finished):
        raise _error('remote_active', directory)
    return full


def _entries(directory, identifier, name, *, additional_aliases=()):
    entries = []
    old_root = origin(task_root(directory))
    aliases = {str(directory), str(old_root / '.charmm-gui') if directory.name == '.charmm-gui' else str(directory), *additional_aliases}
    for registry in _registries():
        folders = [registry / 'names', registry / 'run-history']
        if any(path.is_symlink() for path in folders):
            raise _error('unsafe_index', directory, path=str(registry))
        candidates = [*folders[0].glob('*.json'), *folders[1].glob('*.json')]
        if (registry / 'latest-run.json').exists():
            candidates.append(registry / 'latest-run.json')
        if len(candidates) > 10000:
            raise _error('index_limit', directory, path=str(registry))
        for path in sorted(candidates):
            try:
                record, digest = _record(path)
            except (OSError, ValueError):
                if path == registry / 'names' / (name + '.json'):
                    raise _error('unsafe_index', directory, path=str(path)) from None
                continue
            matching = (record.get('task_id') == identifier if record.get('task_id') is not None
                        else isinstance(record.get('directory'), str) and record['directory'] in aliases)
            if matching and (identifier is not None or record.get('task_id') is None):
                entries.append({'registry': registry, 'path': path, 'sha256': digest,
                                'relative': path.relative_to(registry), 'bytes': path.stat().st_size})
    return entries


def _missing(target):
    """A task whose directory is gone: its name record gives the directory and UUID."""
    token = str(target)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', token):
        raise ToolError(key='cleanup.missing_not_indexed', next_step='molsysforge jobs list')
    for registry in _registries():
        path = registry / 'names' / (token + '.json')
        if path.is_file():
            record, _ = _record(path)
            if record.get('name') == token and isinstance(record.get('directory'), str):
                directory = Path(record['directory']).resolve()
                if directory.exists():
                    raise _error('missing_present', directory, path=str(task_root(directory)))
                return directory, record.get('task_id'), token
    raise ToolError(key='cleanup.missing_not_indexed', next_step='molsysforge jobs list')


def forget(target, *, yes=False):
    """Default: a read-only plan. With yes, delete this task's index records.

    Tasks that are running, or whose submission outcome is unknown or still
    active remotely, are refused. Task files and remote jobs are not touched;
    `jobs status DIR` still works on the directory afterwards.
    """
    try:
        directory, present = tasks.resolve_run(target).resolve(), True
    except ToolError as error:
        if error.key != 'jobs.directory_missing':
            raise
        (directory, identifier, name), present = _missing(target), False
    if present:
        _safe_to_forget(directory)
        identifier = task_id(directory)
        name = tasks._job_metadata(directory).get('name') or str(task_root(directory))
    found = _entries(directory, identifier, name)
    result = {'state': 'forget_plan', 'name': name, 'directory': str(task_root(directory)), 'task_id': identifier,
              'index_records': len(found), 'index_files': [str(item['path']) for item in found],
              'missing_directory': not present, 'task_data_preserved': True, 'remote_requests': 0,
              'next_step': shlex.join(['molsysforge', 'jobs', 'forget', str(target), '--yes'])}
    if not yes:
        return result
    with ExitStack() as stack:
        for registry in _registries():
            names = registry / 'names'
            names.mkdir(mode=0o700, parents=True, exist_ok=True)
            stack.enter_context(index_lock(names))
        if present:
            stack.enter_context(run_lock(directory))
            _safe_to_forget(directory, check_process=False)
        found = _entries(directory, identifier, name)
        for item in found:
            item['path'].unlink(missing_ok=True)
    result.update(state='forgotten', index_records=len(found), index_files=[str(item['path']) for item in found],
                  next_step='molsysforge jobs list')
    return result
