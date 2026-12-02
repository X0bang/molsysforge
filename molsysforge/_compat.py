"""Explicit legacy Python imports; internal code must use canonical modules.

The compatibility registry is not an import hook. It is consulted only when
an external caller explicitly imports one of the small legacy shim files.
"""

from importlib import import_module
import sys

MODULE_ALIASES = {
    'molsysforge.acceptance': 'molsysforge.pipeline.acceptance',
    'molsysforge.api': 'molsysforge.remote.api',
    'molsysforge.archive_transport': 'molsysforge.remote.archive_transport',
    'molsysforge.artifacts': 'molsysforge.pipeline.artifacts',
    'molsysforge.auth': 'molsysforge.store.auth',
    'molsysforge.background': 'molsysforge.pipeline.background',
    'molsysforge.batch': 'molsysforge.pipeline.batch',
    'molsysforge.build_command': 'molsysforge.pipeline.build_command',
    'molsysforge.build_config': 'molsysforge.pipeline.build_config',
    'molsysforge.config': 'molsysforge.pipeline.config',
    'molsysforge.delivery': 'molsysforge.pipeline.delivery',
    'molsysforge.doctor': 'molsysforge.store.doctor',
    'molsysforge.full_build': 'molsysforge.pipeline.full_build',
    'molsysforge.helptext': 'molsysforge.locales.helptext',
    'molsysforge.http_retry': 'molsysforge.remote.http_retry',
    'molsysforge.i18n': 'molsysforge.locales.i18n',
    'molsysforge.input_sources': 'molsysforge.chem.input_sources',
    'molsysforge.inputs': 'molsysforge.chem.inputs',
    'molsysforge.layout': 'molsysforge.store.layout',
    'molsysforge.managed': 'molsysforge.pipeline.managed',
    'molsysforge.multicomponent': 'molsysforge.chem.multicomponent',
    'molsysforge.pdb_normalization': 'molsysforge.chem.pdb_normalization',
    'molsysforge.pipeline.archive_transport': 'molsysforge.remote.archive_transport',
    'molsysforge.pipeline.progress': 'molsysforge.presentation.progress',
    'molsysforge.pose_validation': 'molsysforge.chem.pose_validation',
    'molsysforge.precheck': 'molsysforge.chem.precheck',
    'molsysforge.preview': 'molsysforge.pipeline.preview',
    'molsysforge.progress': 'molsysforge.presentation.progress',
    'molsysforge.reconcile': 'molsysforge.remote.reconcile',
    'molsysforge.reporting': 'molsysforge.presentation.reporting',
    'molsysforge.run_logging': 'molsysforge.store.run_logging',
    'molsysforge.store.background': 'molsysforge.pipeline.background',
    'molsysforge.store.delivery': 'molsysforge.pipeline.delivery',
    'molsysforge.store.managed': 'molsysforge.pipeline.managed',
    'molsysforge.structure': 'molsysforge.chem.structure',
    'molsysforge.sweep': 'molsysforge.pipeline.sweep',
    'molsysforge.terminal_output': 'molsysforge.presentation.terminal_output',
    'molsysforge.updater': 'molsysforge.pipeline.updater',
    'molsysforge.validation': 'molsysforge.chem.validation',
    'molsysforge.web': 'molsysforge.remote.web',
    'molsysforge.web_state': 'molsysforge.remote.web_state',
    'molsysforge.workflow': 'molsysforge.pipeline.workflow',
}


def install_alias(name):
    module = import_module(MODULE_ALIASES[name])
    sys.modules[name] = module
    return module
