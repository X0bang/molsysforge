# Bilingual error migration list

**English** | [中文](I18N-TODO.zh-CN.md)

Frequent authentication/API/CLI errors, and errors from shared configuration validation, input file lookup, file system paths and some task records, are in the bilingual catalog. All exception calls in build_command, full_build, managed and workflow supply a key, and AST regressions prevent dynamic wrappers from being missed; historical JSON messages keep the original text. Old calls that pass no `key` still keep their original text. For new text, use `ToolError(key=..., params=...)`, provide both Chinese and English and keep the placeholders consistent.

YAML errors show the actual configuration path and a local recheck command that can be run after fixing the problem, without echoing configuration values or the parser's original text. The baseline check for direct parameters explicitly uses the default modeling parameters and does not pass itself off as the user's custom configuration. Existing JSON messages stay compatible as far as possible; translation and context are provided by the added message_key/message_params/details, and historical records are not rewritten.

## Static error calls not yet migrated

Listed by current canonical subpackage path: calls in the AST whose first argument to ToolError/AuthError/SubmissionUnknown is a static or formatted string and which pass no key. Dynamically wrapped calls, ordinary status text and labels inside images are not counted; the call count is not the number of distinct English messages, and not every entry appears in the terminal.

| File | Calls |
| --- | ---: |
| [chem/input_sources.py](../molsysforge/chem/input_sources.py) | 27 |
| [chem/inputs.py](../molsysforge/chem/inputs.py) | 35 |
| [chem/multicomponent.py](../molsysforge/chem/multicomponent.py) | 58 |
| [chem/pose_validation.py](../molsysforge/chem/pose_validation.py) | 25 |
| [chem/precheck.py](../molsysforge/chem/precheck.py) | 10 |
| [chem/preview.py](../molsysforge/chem/preview.py) | 15 |
| [chem/structure.py](../molsysforge/chem/structure.py) | 3 |
| [chem/validation.py](../molsysforge/chem/validation.py) | 46 |
| [commands/preview.py](../molsysforge/commands/preview.py) | 1 |
| [pipeline/acceptance.py](../molsysforge/pipeline/acceptance.py) | 15 |
| [pipeline/artifacts.py](../molsysforge/pipeline/artifacts.py) | 4 |
| [pipeline/batch.py](../molsysforge/pipeline/batch.py) | 16 |
| [pipeline/preview.py](../molsysforge/pipeline/preview.py) | 9 |
| [pipeline/sweep.py](../molsysforge/pipeline/sweep.py) | 38 |
| [presentation/reporting.py](../molsysforge/presentation/reporting.py) | 1 |
| [remote/archive_transport.py](../molsysforge/remote/archive_transport.py) | 7 |
| [remote/web.py](../molsysforge/remote/web.py) | 23 |
| [store/locking.py](../molsysforge/store/locking.py) | 1 |
| [store/run_manifest.py](../molsysforge/store/run_manifest.py) | 2 |

Total: 336 static/formatted calls.

## Remaining work

- Molecular parsing, chemical mapping and component configuration errors in chem/inputs, input_sources and multicomponent.
- Detailed structural/scientific review text in validation, pose_validation, acceptance and precheck.
- Remaining error and recovery text in batch, sweep, preview and HTTP/archive handling.
- Dynamic error wrappers, old records, labels inside images and ordinary status strings not listed in the static table above still need checking category by category; a zero in the table does not mean bilingual coverage is complete.

Error categories, JSON keys, submission states and retry semantics are not translated. Text migration does not resubmit tasks, rewrite sessions or reseal evidence; submission_unknown must still be reconciled read-only, and POSTs are not resent automatically.
