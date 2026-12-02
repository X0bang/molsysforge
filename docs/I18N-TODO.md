# Bilingual error migration list

**English** | [中文](I18N-TODO.zh-CN.md)

Frequent authentication/API/CLI errors, and errors from shared configuration validation, input file lookup, file system paths and some task records, are in the bilingual catalog. All exception calls in build_command, full_build, managed and workflow supply a key, and AST regressions prevent dynamic wrappers from being missed; historical JSON messages keep the original text. Old calls that pass no `key` still keep their original text. For new text, use `ToolError(key=..., params=...)`, provide both Chinese and English and keep the placeholders consistent.

YAML errors show the actual configuration path and a local recheck command that can be run after fixing the problem, without echoing configuration values or the parser's original text. The baseline check for direct parameters explicitly uses the default modeling parameters and does not pass itself off as the user's custom configuration. Existing JSON messages stay compatible as far as possible; translation and context are provided by the added message_key/message_params/details, and historical records are not rewritten.

## Static error calls not yet migrated

Listed by current canonical subpackage path: calls in the AST whose first argument to ToolError/AuthError/SubmissionUnknown is a static or formatted string and which pass no key. Dynamically wrapped calls, ordinary status text and labels inside images are not counted; the call count is not the number of distinct English messages, and not every entry appears in the terminal. Line numbers change as the source is modified.

| File | Calls | Lines |
| --- | ---: | --- |
| [chem/input_sources.py](../charmm_gui_cli/chem/input_sources.py) | 27 | 48, 55, 68, 84, 87, 89, 91, 94, 97, 103, 105, 116, 119, 125, 152, 155, 157, 159, 163, 168, 216, 218, 229, 274, 279, 283, 330 |
| [chem/inputs.py](../charmm_gui_cli/chem/inputs.py) | 35 | 83, 103, 113, 120, 128, 132, 134, 141, 146, 168, 184, 187, 215, 224, 273, 275, 281, 295, 300, 321, 344, 350, 353, 377, 451, 458, 461, 541, 543, 567, 569, 571, 575, 586, 590 |
| [chem/multicomponent.py](../charmm_gui_cli/chem/multicomponent.py) | 58 | 31, 51, 54, 56, 58, 60, 64, 82, 85, 100, 105, 107, 110, 114, 117, 122, 126, 144, 146, 148, 173, 175, 185, 187, 193, 195, 203, 211, 219, 223, 228, 233, 243, 246, 255, 264, 347, 349, 353, 356, 359, 365, 373, 437, 439, 441, 444, 447, 452, 455, 483, 489, 496, 498, 515, 517, 525, 529 |
| [chem/pose_validation.py](../charmm_gui_cli/chem/pose_validation.py) | 25 | 23, 26, 34, 36, 46, 52, 55, 60, 66, 69, 81, 86, 92, 96, 103, 106, 114, 122, 148, 152, 154, 162, 165, 171, 175 |
| [chem/precheck.py](../charmm_gui_cli/chem/precheck.py) | 10 | 205, 207, 211, 213, 257, 267, 315, 317, 319, 391 |
| [chem/preview.py](../charmm_gui_cli/chem/preview.py) | 15 | 42, 56, 62, 67, 73, 101, 117, 127, 131, 141, 159, 236, 297, 299, 307 |
| [chem/structure.py](../charmm_gui_cli/chem/structure.py) | 3 | 24, 38, 47 |
| [chem/validation.py](../charmm_gui_cli/chem/validation.py) | 46 | 58, 123, 127, 132, 134, 137, 168, 170, 172, 189, 195, 198, 202, 209, 213, 236, 261, 272, 274, 277, 280, 289, 315, 319, 327, 329, 331, 350, 357, 358, 381, 384, 416, 427, 576, 661, 713, 719, 724, 731, 758, 760, 767, 775, 782, 790 |
| [commands/preview.py](../charmm_gui_cli/commands/preview.py) | 1 | 17 |
| [pipeline/acceptance.py](../charmm_gui_cli/pipeline/acceptance.py) | 15 | 38, 60, 67, 71, 84, 88, 92, 105, 111, 118, 121, 192, 196, 198, 231 |
| [pipeline/artifacts.py](../charmm_gui_cli/pipeline/artifacts.py) | 4 | 19, 31, 38, 53 |
| [pipeline/batch.py](../charmm_gui_cli/pipeline/batch.py) | 16 | 79, 90, 95, 130, 133, 142, 149, 151, 164, 215, 242, 253, 359, 669, 671, 674 |
| [pipeline/preview.py](../charmm_gui_cli/pipeline/preview.py) | 9 | 28, 31, 40, 47, 51, 58, 64, 71, 77 |
| [pipeline/sweep.py](../charmm_gui_cli/pipeline/sweep.py) | 38 | 36, 44, 46, 56, 59, 62, 66, 71, 74, 78, 84, 86, 120, 138, 162, 167, 175, 184, 190, 194, 217, 233, 259, 265, 280, 284, 295, 298, 301, 306, 315, 323, 365, 373, 378, 382, 422, 434 |
| [presentation/reporting.py](../charmm_gui_cli/presentation/reporting.py) | 1 | 211 |
| [remote/archive_transport.py](../charmm_gui_cli/remote/archive_transport.py) | 7 | 44, 57, 73, 81, 83, 85, 89 |
| [remote/web.py](../charmm_gui_cli/remote/web.py) | 23 | 33, 42, 153, 158, 194, 240, 246, 248, 263, 273, 276, 283, 292, 303, 330, 348, 350, 352, 359, 382, 386, 396, 403 |
| [store/locking.py](../charmm_gui_cli/store/locking.py) | 1 | 19 |
| [store/run_manifest.py](../charmm_gui_cli/store/run_manifest.py) | 2 | 13, 15 |

Total: 336 static/formatted calls.

## Remaining work

- Molecular parsing, chemical mapping and component configuration errors in chem/inputs, input_sources and multicomponent.
- Detailed structural/scientific review text in validation, pose_validation, acceptance and precheck.
- Remaining error and recovery text in batch, sweep, preview and HTTP/archive handling.
- Dynamic error wrappers, old records, labels inside images and ordinary status strings not listed in the static table above still need checking category by category; a zero in the table does not mean bilingual coverage is complete.

Error categories, JSON keys, submission states and retry semantics are not translated. Text migration does not resubmit tasks, rewrite sessions or reseal evidence; submission_unknown must still be reconciled read-only, and POSTs are not resent automatically.
