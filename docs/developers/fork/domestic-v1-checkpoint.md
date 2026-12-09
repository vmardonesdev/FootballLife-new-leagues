# Domestic Cups V1 consolidation checkpoint

This checkpoint starts from operator Stage 1 commit `d507f49` and preserves the
operator-verified source continuation `31d769d`. The primary worktree Git index remains
read-only, so the recoverable checkpoint is committed through the established
independent repository:

`out/checkpoints/domestic-cups-stage1.git`

Ref: `v1-consolidation` (and `master` at the same commit).

## Files in the checkpoint

- `.gitignore`
- `docs/developers/fork/domestic-poc01.md`
- `docs/developers/fork/domestic-runtime-stage1.md`
- `docs/developers/fork/domestic-v1-checkpoint.md`
- `tools/domestic_calendar.py`
- `tools/domestic_groups.py`
- `tools/domestic_rules.py`
- `tools/domestic_runtime.py`
- `tools/domestic_runtime_lab.py`
- `tools/leaguebuilder.py`
- `tools/modstudio/lang/es.json`
- `tools/modstudio/lang/fr.json`
- `tools/modstudio/lang/hr.json`
- `tools/modstudio/lang/pt.json`
- `tools/modstudio/pages/domestic.py`
- `tools/modstudio/pages/domestic_widgets.py`
- `tools/native/README.md`
- `tools/native/fl26domestic_draw.h`
- `tools/native/fl26domestic_runtime.h`
- `tools/native/test_domestic_draw.c`
- `tools/native/test_domestic_runtime.c`
- `tools/test_domestic_calendar.py`
- `tools/test_domestic_groups.py`
- `tools/test_domestic_participants.py`
- `tools/test_domestic_runtime.py`
- `tools/test_domestic_workspace.py`
- `tools/test_flexible_knockout.py`

The independent repository also retains every file committed in the earlier Stage 1
checkpoint. Generated `out/` content is intentionally outside Git and remains at its
documented paths.

## Verification recorded at checkpoint

- Domestic Python discovery: 47 passed, 6 skipped because available interpreters lack
  Lupa/LuaJIT.
- Domestic workspace: 114 checks passed.
- Cups page: 55 checks passed.
- Flexible knockout native suite: passed for 2-, 16-, 22-, 32-, 46-, 48-, 64-, 92-,
  116- and 128-club graphs; both match-ID widths; isolation, recovery and rollover.
- Native domestic rules: passed.
- Native runtime contract version 2: passed.
- Native deterministic draw: same-edition replay and next-edition redraw passed.
- Native ownership modes: late, legacy-conflict, partial, FL26 and FL27 passed.
- Native Join door: staged suppression, confirmation, failure and legacy forwarding
  passed.
- GCC DLL: `out/native-v1/fl26swiss.dll`, SHA-256
  `3912a34596985cee44469ceaf29a23feded06e7982778e8e385a04e8292fb15a`.
- Zig 0.16.0: not passed. Workspace-local caches were writable from PowerShell, but
  every Zig sub-compilation failed with `Unexpected` while writing its cache.

## Laboratory

The isolated, unlaunched laboratory is `out/domestic-runtime-lab-v1c/`. Its manifest
records the four worlds, complete divisions, draw contracts, IDs, counts and native
artifact hashes. No FL27 or Sider process was launched and no game installation or
personal save was changed.

Compilation and offline harnesses are not FL27 runtime acceptance.
