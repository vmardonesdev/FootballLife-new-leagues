# Integration and Release Guide

**Status:** Engineering handoff document  
**Current source:** `c6fdefb`  
**Domestic baseline:** `390c54c`  
**Audit date:** 2026-12-10

## Purpose

This guide helps Mato continue, redesign or integrate the Domestic Cups
Overhaul into a newer Mod Studio release.

It distinguishes:

- Confirmed repository dependencies.
- Potential integration conflicts.
- Recommended integration strategies.
- Commands suitable for future execution.
- Checks that have not been performed.

No integration, merge, cherry-pick, rebuild or runtime launch was
performed while preparing this document.

The original planned feature set remains the intended project scope.
Stage 1 is a historical implementation boundary. Mato retains discretion
over architecture and final release scope.

## Repository and branch identification

Expected worktree:

```text
out/worktrees/domestic-cups-overhaul
```

Expected branch:

```text
feat/domestic-cups-overhaul
```

Expected source HEAD:

```text
c6fdefb0229fc9ced6f217a215c08f3b3880aee8
```

Domestic feature baseline:

```text
390c54c2c30e55c4de940fa14b05fd02c768a032
```

Upstream beta merge base:

```text
c2ea7dbaec034915b663dbf39f50c572a01b6c73
```

The upstream beta is available locally as `origin/beta-0.5.0`. A current
official `main` or 0.5.0 integration target was not available for
verification in this worktree.

## Commit boundaries

### Domestic commit range

The Domestic series begins at `85aa7f3` and currently ends at `c6fdefb`.

```text
390c54c..c6fdefb
```

This range contains 40 commits and changes 71 files.

### Predecessor commits

The range:

```text
c2ea7db..390c54c
```

contains 68 predecessor PR #177 commits. They include UI-02 through UI-14,
qualification work, artwork work and shared picker changes.

These commits are not part of the 40-commit Domestic implementation
series. Some are functional prerequisites because the Domestic branch was
developed on top of PR #177. Others are independent branch work.

Do not describe the entire `c2ea7db..c6fdefb` range as Domestic Cups.

### Logical Domestic groups

| Group | Commits | Main scope |
|---|---|---|
| Identity and ownership | `85aa7f3`, `7c6eda6`, `da8100b`, `59b29cb` | Advanced request schema, staging, ownership and door guard |
| Participant and knockout planning | `2c68859`, `f464927`, `0957336`, `c0e1ada`, `0496cbf` | Divisions, graphs, runners and recovery |
| Groups, rules and calendar | `789b267`, `cb2682e` | Group planning, per-round rules, draws and scheduling |
| Domestic UI | `5692e52`, `28dcb0e`, `27fa203`, `a73c1a8`, `97d52e2` | Workspace, selector, editor and mode transitions |
| UI and relationship refinement | `5b3f606`, `6984ec1`, `1c9e603`, `42b2739` | Participants, removal, diagrams and league links |
| Atomic management | `5df6ce1`, `a672e65` | Format planning, dependencies, qualification and relationship cleanup |
| Classic/Advanced PoC | `464ffcb`, `51ddf4e`, `599f409`, `e43c111`, `18401ca`, `d6fcb43`, `faec44f`, `99c00f4`, `12bf4bd`, `d693daa`, `94c4b74`, `ac34c26`, `af759a1`, `9af6658` | Native viability work and live evidence |
| Consolidated Stage 1/V1 | `d507f49`, `d3fa44d` | Generalized runtime, frozen scope and laboratory |
| Post-V1 fixes | `ff7d1d5`, `c6fdefb` | Output path, premature edition and packed IDs |

## Dependency and shared-file analysis

| File/area | Dependency | Integration risk |
|---|---|---|
| `tools/modstudio/pages/cups.py` | Existing lazy Builder-page lifecycle | High; central tab factory and draft orchestration changed |
| `tools/modstudio/pages/domestic.py` | New workspace plus legacy editors | High; largest new UI file |
| `tools/modstudio/pages/domestic_widgets.py` | Shared Domestic controls | Medium-high; depends on UI helpers and theme |
| `tools/modstudio/pages/cup_editors.py` | Classic bookkeeping and removal guards | High; shared with existing cup tables and League Editor |
| `tools/modstudio/pages/builder.py` | League Editor, qualification, cup dates and dialogs | High; large shared file with additional PR #177 changes |
| `tools/modstudio/pages/leagues.py` | League navigation and relationship links | Medium; likely to conflict with later UI work |
| `tools/modstudio/project.py` | League/cup rename propagation | Medium; shared project model |
| `tools/leaguebuilder.py` | Plan, Build, IDs, staging and classic paths | Very high; central integration file |
| `tools/fl26world.py` | World serialization | High; runtime loader depends on exact lines |
| `sider/experimental/fl26swiss.lua` | Lua loader and ABI declaration | Very high; executable-signature and hook changes |
| `tools/native/fl26swiss.c` | Existing Swiss module plus domestic runtime | Very high; monolithic native file |
| `tools/native/fl26join.c` | Stock-door callback | High; independent DLL and release artifact |
| `tools/mkleague.py` | Empty table append support | Medium; shared table writer |
| `tools/modstudio/country_picker.py` | Shared searchable country control | Medium; used outside Cups |
| Tests and UI scripts | New behavior and changed layout | Medium; expected numbers/content may differ on release |

Classic generation, League Editor, qualification, picker and other shared
modules should be integrated by semantic change, not by replacing the
whole file with the Domestic branch version.

## Recommended integration strategies

### Strategy A: Cherry-pick the audited series

Create a separate integration branch from a verified newer release and
cherry-pick the audited Domestic commits in dependency order.

Advantages:

- Preserves reviewed history.
- Makes conflicts and adaptations visible.
- Keeps unrelated predecessor commits out.

Trade-offs:

- The 40 commits were authored against `390c54c`.
- Shared files may have changed substantially.
- Some commits combine contracts, tests and UI dependencies.
- Late fix commits assume earlier API shapes.

Do not assume that all commits apply cleanly.

A future command template, after an integration branch exists:

```powershell
git cherry-pick -x <commit>
```

Use it commit by commit. Stop and review any conflict.

### Strategy B: Thematic integration branches or patches

Group the logical changes into smaller patch series:

1. Recipe/schema and Builder contracts.
2. Classic UI and bookkeeping.
3. Domestic selector and Advanced editor.
4. Native source and loader.
5. Tests and evidence harnesses.

Advantages:

- Easier review against a newer release.
- Allows partial continuation without accepting the complete architecture.

Trade-offs:

- Requires manual reconstruction or squashing.
- Can lose commit-level provenance unless documented.
- Intermediate states may not compile.

### Strategy C: Reimplement against current interfaces

Use this source as a reference implementation and port selected contracts to
the newer release.

Advantages:

- Best fit for a substantially changed Builder or native architecture.
- Allows Mato to redesign interfaces and final scope.

Trade-offs:

- Highest engineering cost.
- Tests and evidence must be mapped to new code.
- Historical commits become evidence references rather than direct
  integration units.

No strategy is established as the release approach. This guide records
options and evidence, not a scope decision.

## Likely upstream conflicts

### UI conflicts

Likely conflict areas:

- Cup tab construction in `pages/cups.py`.
- League Editor sections and cup controls.
- Qualification presentation and draft handling.
- Shared picker/theme/application-close behavior.
- Existing PR #177 UI behavior if the newer release already includes a
  squashed or modified version.

Resolve layout and lifecycle behavior according to the newer UI
architecture. Do not blindly restore older PR #177 assumptions.

### Builder and schema conflicts

Likely changes:

- Recipe normalization.
- `has_edits()`.
- Competition/cup allocation.
- ID-ledger structures.
- Table staging.
- World writer invocation.
- Classic cup generation.

The Domestic implementation depends on Builder interfaces that may have
changed after `390c54c`.

### Native conflicts

The native module is the highest-risk area:

- Function RVAs and signatures are build-specific.
- `fl26swiss.c` contains many unrelated features.
- `fl26join.c` has its own hook set.
- The new domestic door requires synchronized Join and Swiss binaries.
- A newer executable may not match the recorded FL27 27.1.2 signatures.

Changing any mandatory signature should fail closed. Do not relax or bypass
the checks merely to install the module.

### Test conflicts

Expected UI counts, layout dimensions and recipe shapes may differ in a
newer release. Update tests only after distinguishing:

- Intentional upstream behavior.
- Domestic behavior.
- Changed dependencies.
- Genuine regression.

## UI and League Editor integration

The Domestic workspace depends on:

- Builder page lifecycle and deferred editor mounting.
- Shared dialogs, theme helpers and artwork caches.
- Country picker and league ordering.
- League Editor source values.
- Qualification draft integration.

The League Editor relationship panel:

- Reads saved recipes without invoking Builder.
- Opens the exact Domestic cup.
- Refuses navigation while league edits are dirty.

When integrating into a newer release:

1. Preserve equivalent dirty-draft behavior.
2. Keep one authoritative cup editor for saved leagues.
3. Keep initial league-creation controls available.
4. Preserve lower-division cup participation, date, third-cup and finals
   settings that remain league-specific.
5. Verify qualification and Cinematics guards before allowing cup removal.

## Classic recipe compatibility

Classic compatibility requirements:

- Recipes without `advanced_domestic_cups` require no migration.
- `game_cups` and league cup fields remain authoritative.
- Existing `cup_ids` and ledger pins remain valid.
- Existing names, logos, dates and qualification references remain in
  their established fields.
- New UI workflows may update these same fields but must not require a
  parallel Classic schema.

The architecture preserves the Classic contract by design. Complete
regression-free compatibility has not been proven across every Classic cup
shape and newer upstream releases.

## Advanced recipe and world-file contracts

### Recipe

Integration must preserve syntactically valid ownership forms. The
following generated knockout request is supported by the current Advanced
Build contract:

```json
{
  "advanced_domestic_cups": [
    {
      "kind": "league",
      "code": "FL_ADV_EXAMPLE",
      "name": "Example League Cup",
      "format": "knockout",
      "divisions": [
        {"added": "Runtime League"}
      ],
      "draw": {"method": "fixed"}
    }
  ]
}
```

An original National Cup can be customized in place while retaining its
competition identity:

```json
{
  "kind": "national",
  "code": "CHILE_D1_CUP",
  "original": {
    "cid": 56,
    "reg": 68
  },
  "format": "knockout",
  "divisions": [
    {"original": 67}
  ],
  "draw": {"method": "fixed"}
}
```

The generated Classic-slot anchor below is a valid planning contract, but
the current Build gate rejects it as outside the supported ownership
handoff:

```json
{
  "kind": "national",
  "code": "FL_ADV_C_EXAMPLE",
  "classic": {
    "source": "ours",
    "host": "Example League"
  },
  "format": "knockout",
  "divisions": [
    {"added": "Example League"}
  ],
  "draw": {"method": "fixed"}
}
```

Groups + Knockout is likewise a valid planning contract, but the current
Build gate rejects it until the native runtime is implemented:

```json
{
  "kind": "national",
  "code": "CHILE_D1_CUP",
  "original": {
    "cid": 56,
    "reg": 68
  },
  "format": "groups_knockout",
  "divisions": [
    {"original": 67}
  ],
  "group_stage": {
    "legs": 1,
    "qualifiers": 2
  }
}
```

Current Build restrictions do not define final product scope:

- Groups + Knockout runtime remains pending.
- Advanced Super Cups remain planned.
- Generated Classic-slot ownership remains pending a safe handoff.

### World file

The loader requires:

```text
domestic_owner 1 <count> <cid>:<reg>:<suppress>,...
domestic_cup data=<versioned packet>
```

The number of claims and cup packets must match.

An Advanced world must ship with the matching Lua and DLL contracts. Older
module line-skipping behavior is not a compatibility guarantee.

## Competition identity, ID ledger and qualification

### Identity

- Original National Cup conversion retains its CID/regulation.
- Generated Advanced cups receive fresh IDs and `FL_ADV_*` codes.
- One regulation is reserved per cup.
- Previous IDs are pinned through `prev_cup_ids`.
- Removed or renamed competitions must continue to follow the ID-ledger
  policy of the target release.

### Qualification

Integration must preserve:

- Original competition references during in-place conversion.
- Cup-winner sources used by continental qualification.
- Dependency blocking during removal.
- Deterministic reassignment to free positions in the same source.
- CONCACAF stage and preliminary-marker preservation.
- Atomic relationship between cup removal and qualification patches.

No live career qualification regression was completed for the new
reassignment path.

## Native source, Lua loader and DLL synchronization

Required capability set:

- `sider/experimental/fl26swiss.lua`
- `fl26swiss.dll`
- `fl26join.dll`
- Built world file and staged tables
- Matching FL executable and Swiss/Join signatures

The Lua loader checks required exports before installing hooks. The native
module checks ownership, cup contracts and engine signatures.

Do not integrate:

- New Lua with an old Swiss DLL.
- Old Lua with a new Swiss DLL.
- New Swiss without the Join guard required for stock replacement.
- A lab DLL as a production release binary without provenance.

## Stale tracked binary warning

Source changed, but the checked-in binaries do not represent the current
Domestic implementation.

Tracked hashes:

```text
sider/experimental/fl26swiss.dll
80D14A0EA7822722BBC50F825322630A07D1C4D8BAFDD862875CC66064C22803

sider/fl26join.dll
C1549C2A01069C8C202554659234D0D0FD47BA8ED149401F7EE9247039A268A4
```

The B03 live artifact is different:

```text
DC5ECD3756D67B7F02C78447EC1511478FDB37F376719A17AC9BBE45E6523414
```

No exact `c6fdefb` build is retained.

## Required compilation and ABI verification

Future release preparation should:

1. Verify the target executable version and hashes.
2. Build `fl26swiss.dll` and `fl26join.dll` from the accepted source.
3. Record compiler, version, flags, source commit and output hashes.
4. Confirm required DLL exports.
5. Confirm Lua declarations match native function signatures.
6. Confirm mandatory engine code signatures.
7. Confirm ownership/cup/door/install behavior in an isolated process.
8. Confirm the world and DLL contract versions match.

Repository build scripts exist:

```text
tools/native/build-swiss.sh
tools/native/build-join.sh
```

They were not run in this phase.

The current tracked binaries must not be used as evidence that current
source compiles or installs.

## Safe handling of the independent checkpoint repository

Location:

```text
out/checkpoints/domestic-cups-stage1.git
```

Known refs:

```text
stage1           31d769d
v1-consolidation 9dda7ea
```

`31d769d` is not an ancestor of `c6fdefb`. It is a recoverable snapshot.

Safe inspection commands:

```powershell
git --git-dir=out/checkpoints/domestic-cups-stage1.git show-ref
git --git-dir=out/checkpoints/domestic-cups-stage1.git log --graph --decorate --oneline --all
```

Do not merge this independent root or treat it as an additional feature
branch. Use it only to compare preserved source.

## Laboratory and evidence preservation

Preserve:

- All `out/domestic-poc-lab/` profiles, readbacks and saves.
- All `out/advanced-*` logs, DLLs, save copies and state files.
- `out/domestic-runtime-lab-v1c/` and earlier failed laboratories.
- `out/domestic-runtime-live-v1/` including the B04 logs.
- Native B02/B03 artifacts.

Do not:

- Clean `out/`.
- Reuse retained directories as scratch destinations.
- Archive or move profiles without the documented ownership checks.
- Treat experimental DLLs as current release artifacts.

## Recommended offline regression sequence

These are recommended future checks, not executed in this phase.

### Python

Run the focused suites covering:

```text
test_advanced_domestic_cups.py
test_domestic_participants.py
test_flexible_knockout.py
test_domestic_groups.py
test_domestic_calendar.py
test_domestic_management.py
test_domestic_runtime.py
test_domestic_owners_lua.py
```

Record the exact interpreter, dependency state and pass/skip counts.

### Qt

Run:

```text
test_domestic_workspace.py
test_cups_page.py
related League Editor sections
```

Use offscreen mode and disposable data.

### Native

Compile and run:

```text
test_domestic_owners
test_domestic_door
test_domestic_knockout
test_domestic_runner
test_domestic_rules
test_domestic_groups
test_domestic_draw
test_domestic_runtime
```

Test both supported match-ID layouts where harnesses provide them.

### Generated-world

Use a new output directory:

```powershell
python tools/domestic_runtime_lab.py --base <read-only-pesdb> --output out/domestic-runtime-lab-new
```

The output must not already exist.

Verify:

- Four worlds build.
- World packets and ownership counts match.
- Candidate table rows are isolated.
- IDs are stable across a second plan using the ledger.

## Isolated FL27 runtime acceptance sequence

Future execution requires explicit authorization.

Use the isolated Standard Eight case first.

1. Verify the exact executable and profile routing.
2. Install matched Lua, Swiss and Join binaries.
3. Mount only the test world.
4. Create a fresh disposable career.
5. Verify registration and opening participants.
6. Verify exactly four opening quarter-final fixtures and their calendar
   placement. Do not require the two semi-finals or final to exist at
   this point.
7. Verify one user fixture route and Competition Info.
8. Simulate the four quarter-finals.
9. After the results are accepted, verify that exactly two semi-finals
   have been created for the correct quarter-final winners.
10. Simulate the two semi-finals.
11. After both results are accepted, verify that exactly one final has
    been created for the correct semi-final winners.
12. Play or simulate the final and verify champion retention.
13. Save, restart and reload the completed edition.
14. Verify rollover cleanup and a fresh edition.

After that passes, separately test:

- Nine clubs with byes.
- Two-leg options.
- Random draw replay.
- Staggered entry.
- Multiple Advanced cups.
- Classic and Advanced coexistence.
- Groups after implementation.
- Advanced Super Cups after implementation.

Do not begin with all complex cases in one career.

## Release-readiness checklist

### Source and contracts

- [ ] Choose the final source revision.
- [ ] Confirm final product scope and architecture.
- [ ] Resolve or explicitly gate B04.
- [ ] Review mixed-leg date handling.
- [ ] Review `has_edits()`.
- [ ] Align the visible Build status with the actual gate.
- [ ] Review production calendar commitment integration.
- [ ] Review date-callback and rollover lifecycle behavior.
- [ ] Document canonical recipe and world-file contracts.

### UI

- [ ] Verify Domestic workspace in supported window sizes.
- [ ] Verify all languages and labels.
- [ ] Verify Classic/Advanced conversion.
- [ ] Verify removal review and qualification messages.
- [ ] Verify League Editor navigation and dirty-draft protection.

### Native

- [ ] Build matched Swiss and Join DLLs.
- [ ] Record hashes and compiler provenance.
- [ ] Verify exports and engine signatures.
- [ ] Verify ownership, stock suppression and one-use door behavior.
- [ ] Run isolated generalized acceptance.

### Compatibility

- [ ] Verify no-op Classic recipe output.
- [ ] Verify existing Classic Build/regression suite.
- [ ] Verify ID ledger and previous-world pins.
- [ ] Verify backward handling of old Advanced recipes.
- [ ] Verify old modules fail closed or remain safely outside Advanced worlds.
- [ ] Verify export/import of the new world lines.

### Evidence

- [ ] Preserve all old laboratories.
- [ ] Record new test counts with exact commands.
- [ ] Record runtime logs, saves, journals and hashes.
- [ ] Review all evidence before release.

## Rollback and recovery

Before integration:

- Preserve the complete current branch and worktree.
- Preserve the independent checkpoint repository.
- Identify the exact release baseline.
- Keep unrelated prerequisites separate.

During integration:

- Work in a separate branch/worktree.
- Do not overwrite the provisional branch.
- Resolve one subsystem at a time.
- Use reversible file-level changes.
- Keep old and new runtime laboratories distinct.

During Build/runtime testing:

- Close FL27 and Sider before changing overlays.
- Save the last accepted career separately.
- Record hashes of worlds, saves, journals and DLLs.
- Stop at the first unexpected native mutation.
- Close without saving after a failed experiment.
- Restore the accepted lab configuration through documented lab controls.

Do not use broad resets or directory deletion to “clean up” uncertain state.

## Maintainer discretion

Mato may:

- Simplify or redesign the architecture.
- Replace the queue/runtime design with a better native mechanism.
- Change or remove individual features when justified by engine
  limitations, complexity, reliability, compatibility or maintenance
  cost.
- Keep Groups and Advanced Super Cups as planned features or decide
  otherwise.
- Change the recipe/world contracts with a compatibility plan.

No feature cuts or postponements are requested by this handoff. A stable
and maintainable implementation is preferable to maximum feature
coverage.

## Related documents

- [HANDOFF.md](HANDOFF.md)
- [FUNCTIONAL_CHANGES.md](FUNCTIONAL_CHANGES.md)
- [CHANGELOG_TECHNICAL.md](CHANGELOG_TECHNICAL.md)
- [KNOWN_ISSUES.md](KNOWN_ISSUES.md)
- [RUNTIME_VALIDATION.md](RUNTIME_VALIDATION.md)
