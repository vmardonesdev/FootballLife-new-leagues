# Domestic Cups Overhaul: Engineering Handoff

**Status:** Complete six-document engineering handoff package  
**Audit date:** 2026-12-10  
**Repository:** FL Mod Studio  
**Primary reader:** Mato, FL Mod Studio maintainer

## Executive summary

The Domestic Cups Overhaul redesigns how National Cups, League Cups and
Super Cups are created, configured and managed. It replaces the dense
checkbox tables in `Cups > Game Countries` and `Cups > Our Countries`
with a dedicated `Domestic` workspace, an explicit `Add Cup` flow, a
searchable competition selector and reviewed removal.

The advanced design also introduces a generalized native execution
contract for FL27-based National Cups and League Cups. It supports
complete-division participation, staggered entry, irregular knockout
fields, single- and two-legged rounds, match rules, fixed and annual
random draws, multi-cup scheduling and edition cleanup.

Groups + Knockout and advanced Super Cups remain part of the original
planned feature set. Groups + Knockout has UI and planning
implementations with native runtime work pending. Advanced Super Cups
have completed research, with implementation pending.

The simplified Stage 1 scope is a historical implementation boundary and
development-order decision. It is not a definitive release-scope
decision. Mato is responsible for determining the final product scope.

The implementation should not yet be described as runtime-ready.

There are three distinct bodies of evidence:

1. A hard-coded Advanced PoC was exercised in an isolated FL27
   laboratory. It created fixtures, appeared in Competition Info,
   completed the 2026 edition, reloaded saved results and passed a
   scoped 2027 rollover and quarter-final allocation.
2. A generalized Stage 1/V1 implementation is present in source and has
   extensive offline planning, UI and native-harness coverage.
3. The recorded Stage 1/V1 investigation produced the successive
   B02–B04 live findings. B02 exposed premature edition-2025
   initialization, B03 reached the registration stage, and B04 showed
   that `register_all()` did not establish an active empty master. These
   were stages of one investigation sequence, not separate successful
   validation passes. V1 created no participants or fixtures.

The immediate engineering blocker is the native registration contract
represented by B04. The current committed source has not been rebuilt
into a matching DLL and has not been launched in FL27.

## Original planned feature set

The approved project covered two primary workstreams.

### Workstream 1: National and League Cups

The original objective included:

- Knockout, Staggered Knockout and Groups + Knockout formats.
- Configurable participating divisions.
- All Teams or Best Placed Teams selection.
- Automatic participant totals.
- Flexible field sizes, byes and preliminary rounds.
- Single- and two-legged rounds.
- Draw, seeding and regional-draw options.
- Home, neutral and reversed-venue behavior.
- Extra time, penalties and other tie rules.
- Domestic scheduling.
- Group qualification into a knockout.
- Continental qualification integration.

### Workstream 2: Super Cups

The original objective included:

- Single-match final.
- Two-legged final.
- Four-team Final Four.
- League champion and league-position sources.
- National Cup and League Cup winner or runner-up sources.
- Duplicate-qualifier replacement rules.
- Scheduling and venue configuration.

### Cross-cutting requirements

The project also required:

- Stable competition and regulation identities.
- Preservation of existing Classic recipes and qualification links.
- ID-ledger pinning.
- Save/reload and annual rollover behavior.
- Isolated testing that does not modify personal saves or production
  installations.
- Clear separation of source, offline, compiled and live evidence.

The feature list above is the original planned set. It should not be
confused with the smaller implementation boundary frozen during Stage 1.
Likewise, the existence of a later or more complex feature does not imply
that it is implemented or runtime-validated.

At project initiation, the following areas were outside the approved
research and implementation plan:

- Qualifiers followed by additional groups.
- Dual-path or double-elimination formats.
- Triangular Super Cups.
- League group-format enhancements.
- Unnecessary UI redesign outside the approved Cup and League workflows.
- Apertura/Clausura qualification extensions.

These are historical planning boundaries, not instructions to Mato about
the final product scope.

## Current project status

| Status | Summary |
|---|---|
| UI and recipe redesign | Implemented and extensively covered offline |
| Classic cup paths | Preserved; existing Build paths remain authoritative |
| Advanced ownership and table staging | Implemented offline |
| Advanced National/League Cup planning | Implemented offline |
| Advanced knockout runtime | Implemented in source; not live-validated |
| Advanced V1 live registration | **Blocked at B04** |
| Groups + Knockout | Planned feature; UI and planning implemented; native runtime pending |
| Advanced Super Cups | Planned feature; research complete; implementation pending |
| Generated Classic-slot Advanced plans | Planning supported; restricted by the current Stage 1 Build contract |
| Completed historical bracket presentation | Known incomplete |
| Current committed source compilation | No matching retained artifact for `c6fdefb` |

The maintainable statement of status is:

> The user-facing redesign and advanced planning contracts are materially
> complete. The advanced native implementation has substantial offline
> evidence and a separate live PoC proof of concept, but consolidated V1
> is not runtime-validated.

## Evidence classification

The following terms are used consistently throughout the handoff.

| Class | Meaning |
|---|---|
| Source evidence | Direct inspection of committed source and data structures |
| Offline test evidence | Python, Qt, native harnesses or generated fixtures; no FL27 process or career |
| Compilation evidence | A DLL or harness was built; compilation alone does not establish runtime behavior |
| Advanced PoC runtime evidence | The hard-coded isolated FL27 laboratory implementation |
| Consolidated V1 runtime evidence | The generalized multi-cup contract executing in FL27 |
| Historical report | A previous project note or status statement that may be superseded |
| Inferred | An explanation not directly established by project records |

These classes are not interchangeable. In particular:

- Passing native harnesses do not prove FL27 registration.
- The Advanced PoC does not prove the generalized V1 runtime.
- Generation of a laboratory world does not prove that the world runs.
- B03 reaching the registration stage does not prove that registration
  succeeded or that V1 creates fixtures.
- Appearance of a cup in an offline plan does not establish production
  availability.

## Verified repository baseline and boundaries

### Upstream and feature baselines

| Reference | Commit | Role |
|---|---|---|
| Upstream beta merge base | `c2ea7db` | `origin/beta-0.5.0` baseline available in this worktree |
| Verified feature baseline | `390c54c` | PR #177 head and `refs/baselines/pr-177`; parent of the Domestic work |
| First Domestic commit | `85aa7f3` | “Add opt-in domestic cup identity planning” |
| Current worktree HEAD | `c6fdefb` | “Fix premature domestic edition and packed club IDs” |

The difference from `c2ea7db` to `390c54c` contains 68 predecessor
commits, including UI-02 through UI-14, qualification and artwork work.
These are not part of the 40-commit Domestic series beginning at
`85aa7f3`. They must be reviewed separately when preparing an upstream
integration.

The Domestic series is:

```text
390c54c..c6fdefb
```

It contains 40 commits and changes 71 files.

### Worktree state

During the audit, the branch was `feat/domestic-cups-overhaul` at
`c6fdefb`. Git reported:

```text
M tools/native/fl26swiss_table.h
```

This report is a line-ending/stat artifact. The working file hashes to
the same Git blob as `HEAD`, and `git diff` is empty. No meaningful
uncommitted source change was found. The audit did not refresh the Git
index.

### Independent checkpoint repository

The primary history also contains a checkpoint reference to `31d769d`.
That commit is not an ancestor of `c6fdefb`.

An independent repository exists under:

```text
out/checkpoints/domestic-cups-stage1.git
```

It contains:

- `stage1` at `31d769d`.
- `v1-consolidation` at `9dda7ea`.

The key source files in `31d769d` are blob-identical to `d507f49`. The
V1 consolidation files match `d3fa44d`. The independent repository
preserves recoverable snapshots; it does not alter the ancestry of the
primary branch.

## Important historical checkpoints

| Commit | Meaning |
|---|---|
| `464ffcb` | Isolated Classic/Advanced preflight established |
| `599f409` | Classic registration, entrants and calendar verified live |
| `e43c111` | Classic quarter-final progression and winner advancement verified |
| `12bf4bd` | One direct Advanced PoC fixture created and scheduled |
| `d693daa` | Full quarter-final batch created; player routing initially failed |
| `94c4b74` | Date-vector routing corrected |
| `ac34c26` | Competition Info category exposure corrected |
| `af759a1` | 2026 champion, reload and manual replay recorded |
| `9af6658` | Scoped 2027 rollover cleanup, opening reload and quarter-finals verified |
| `d507f49` | Generalized Stage 1 knockout implementation and offline lab |
| `d3fa44d` | Simplified Stage 1 implementation scope frozen |
| `ff7d1d5` | B01: canonical database output path fixed |
| `c6fdefb` | B02/B03 source fixes committed |

### `9af6658`

This is the strongest live Advanced checkpoint. It proves the
hard-coded PoC could:

- Complete all seven 2026 matches.
- Retain the 2026 champion.
- Recover the same fixtures and results after a full-process reload.
- Remove stale 2026 round slots and calendar links at rollover.
- Preserve historical match records.
- Create and reload 2027 quarter-finals.
- Feed their winners into both 2027 semi-finals.

The 2027 final and champion were not verified. The completed Competition
Info bracket showed only the final even though prior results remained in
native history.

This evidence applies to the PoC architecture, not directly to the
current generic `domestic_runtime_cup` implementation.

## Stage 1 implementation boundary

The scope frozen at `d3fa44d` describes the sequence and boundary used
to consolidate the first generalized implementation. It is not a
maintainer-approved final feature cut.

Three concepts must remain separate:

1. **Planned features:** the original National Cup, League Cup, Super Cup
   and qualification objectives.
2. **Current implementation scope:** what the current source and Build
   contracts accept.
3. **Implementation and runtime status:** what is designed, coded,
   tested offline, exercised in the PoC, blocked in generalized V1, or
   still pending.

### Included in the Stage 1 implementation contract

- National Cup and League Cup.
- Standard/Flexible Knockout.
- Staggered Knockout.
- Groups + Knockout configuration and planning.
- Complete selected divisions.
- Automatic participant totals.
- Automatic byes and home assignment.
- Single or two legs per round.
- Extra time then penalties, or direct penalties.
- Fixed bracket or deterministic annual random draw.
- Multiple Advanced cups in a world.
- Classic and Advanced cups in one world.
- Joint cup scheduling contracts.
- Stable IDs and ledger pinning.
- Scoped stale-edition cleanup.

### Planned features not implemented in Stage 1

- Groups + Knockout native runtime.
- Advanced Super Cups.
- Advanced plans over dynamically generated Classic slots.
- Full historical bracket pagination.
- Live acceptance of the generalized runtime.

### Current Stage 1 contract restrictions

The following options were removed from the active Stage 1 contract or
are rejected by its Build validation. Their absence records the
historical implementation boundary; it does not decide whether they
belong in a future release.

This list records current contract restrictions. It is not a second list
of confirmed product requirements; the status matrix below identifies
which items are supported by the original plan and which are additional
Stage 1 implementation choices.

- Top N division limits.
- Individual club selection or exclusion.
- Geographic or regional draws.
- Manual pots, byes or pairings.
- Variable group size.
- Best-placed qualifiers.
- Custom tiebreakers and away-goals variants.
- Third-place matches and replays.
- Replacement chains.
- Multi-year frequencies.
- Qualifiers followed by additional groups.
- Manual Advanced round or group dates.
- Custom venue order and neutral-venue configuration.

Saved configurations using removed fields are rejected rather than
silently reinterpreted.

## Planned features and implementation status

This matrix covers the complete overhaul at the evidence level currently
available. “Planned” refers to the original project objectives. “Stage 1
implementation” describes the current source contract, not the final
release commitment.

| Feature area | Original plan | Stage 1 implementation | Implementation status | Runtime validation | Current limitation |
|---|---|---|---|---|---|
| Dedicated Domestic workspace | Yes | Tree, editor, overview and shared navigation | Implemented | Offline UI checks | No current visual acceptance log |
| Explicit cup creation | Yes | Add Cup and eligibility routes | Implemented | Offline UI checks | Advanced runtime remains blocked |
| Competition search and metadata | Yes | Country grouping, search, flags, crests and role tags | Implemented | Offline UI checks | Artwork depends on available game/world assets |
| Classic National Cup | Yes | Existing generated and original paths preserved | Implemented | Existing Classic path; partial live control | Final Classic control and rollover not fully covered |
| Classic League Cup | Yes | Existing up-to-one-tier, 44-club format preserved | Implemented | Existing Classic path | Existing native format limits remain |
| Classic Super Cup | Yes | Existing two-club champion-versus-winner path preserved | Implemented | Existing Classic path | Advanced formats pending |
| Advanced National Cup | Yes | Original in-place and generated ownership | Implemented offline | PoC proves a hard-coded National Cup only | Consolidated V1 blocked at B04 |
| Advanced League Cup | Yes | Independent generated cup planning | Implemented offline | No live V1 evidence | Consolidated V1 blocked at B04 |
| Multiple Advanced cups | Yes | Up to 32 cup contracts | Implemented offline | No live evidence | Fixture and scheduling isolation unverified in V1 |
| Classic/Advanced conversion | Yes | Original and generated-slot mode switching | Implemented planning | Offline UI checks | Generated-slot ownership handoff is restricted |
| Complete-division participation | Yes | Every current member selected | Implemented offline | No generalized V1 live evidence | Annual refresh unverified |
| All Teams selection | Yes | Current V1 default | Implemented offline | No generalized V1 live evidence | Membership completeness is mandatory |
| Best Placed Teams | Yes | Dormant resolver retains ranking logic | Partial/dormant | No live evidence | Rejected by current UI/Build contract |
| Top N selection | Yes | Dormant resolver retains ranking logic | Partial/dormant | No live evidence | Rejected by current UI/Build contract |
| Flexible fields and byes | Yes | Irregular 2–128-club graphs | Implemented offline | Native harnesses only | V1 fixture creation blocked |
| Staggered division entry | Yes | Per-division entry-round planning | Implemented offline | Native harnesses only | No V1 live evidence |
| Single-leg and two-leg rounds | Yes | Per-round leg contracts | Implemented offline | Planner/native harnesses | Mixed first-single/later-two-leg source defect |
| Extra time and penalties | Yes | Explicit per-round rule flags | Implemented offline | Native harnesses | V1 live behavior unverified |
| Automatic home assignment | Yes | First pairing side hosts; return reverses | Implemented offline | Native harnesses | V1 live behavior unverified |
| Neutral and custom venue order | Yes | No active Stage 1 UI/Build contract | Pending | None | Current contract rejects it |
| Fixed bracket draw | Yes | Deterministic division order | Implemented offline | PoC fixed graph; offline tests | Generalized V1 unverified |
| Random draw | Yes | Deterministic annual permutation | Implemented offline | Native draw harness only | No V1 live evidence |
| Seeded/regional draws | Yes | Limited parsing/compatibility remnants | Pending in product | None | Current V1 Build rejects methods |
| Groups + Knockout | Yes | Four-club group planning, draws and native helpers | UI/planning implemented; runtime pending | Offline group harnesses only | Production Build rejects the runtime |
| Group qualification/draws | Yes | Random, Seeded and Division Balanced plans | Implemented for planning | Offline tests | Native presentation and handoff pending |
| Automatic cup scheduling | Yes | Joint calendar planner and date vectors | Partial | PoC date vectors; offline calendar tests | Production has no league/continental commitments |
| National Cup winner qualification | Yes | Existing sources retained; removal reassigns places | Implemented offline | No live qualification-career test | Must preserve destination/stage |
| League Cup winner qualification | Yes, related qualification work | No active generic source integration | Research/pending | None | Requires separate integration |
| Advanced Super Cup formats | Yes | Research complete | Implementation pending | None | Single, two-leg and Final Four not built |
| Super Cup source selection | Yes | Classic sources preserved | Partial | Existing Classic path | Advanced source chains unimplemented |
| Individual club selection | Not confirmed as planned | No active contract | Not implemented | None | Not established as original product scope |
| Removal and dependencies | Yes | Reviewed individual/bulk removal | Implemented | Offline UI/management tests | No live career test |
| Continental reassignment after removal | Yes | Deterministic same-source place moves | Implemented offline | Offline validation | No live career test |
| League Editor relationships | Yes | Read-only relationship panel and deep links | Implemented | Offline UI tests | Depends on saved recipe state |
| Stable IDs and ledger pinning | Yes | Original and generated ownership contracts | Implemented offline | Identity/staging tests | Exact release rebuild pending |
| World serialization | Yes | Ownership and execution packet lines | Implemented offline | Loader/native ABI tests | Canonical schema docs incomplete |
| Save/reload | Yes | Native matches and winner state intended as authority | Partial | PoC reload passed; V1 blocked | Generalized V1 reload unverified |
| Rollover | Yes | Scoped cleanup and annual graph refresh | Implemented offline | Hard-coded PoC rollover passed | Generalized V1 rollover unverified |
| Historical bracket presentation | Yes | Current native page reuse | Partial | PoC showed incomplete history | Pagination work incomplete |

## Scope flexibility and maintainer discretion

Mato is free to simplify, redesign, defer or remove individual features
when that is justified by:

- Native engine limitations.
- Disproportionate implementation complexity.
- Runtime reliability concerns.
- Compatibility risks.
- Maintenance costs.

A stable and maintainable implementation is preferable to maximum
feature coverage.

Mato is not required to preserve this project’s exact native
implementation, data contract, UI organization or architectural
approach if a better solution exists.

This handoff records the original planned features, implementation
history and current engineering facts so that decisions can be made with
evidence. It does not recommend specific feature cuts and does not make
release-scope decisions on Mato’s behalf.

## Classic, Advanced PoC and consolidated Advanced V1

### Classic

Classic is the established Builder/native path:

- National Cups use `national_cups()` and `mkcup`.
- League Cups use the supported `mkccup` shape.
- Super Cups use the existing two-club path and `gsuper`.
- IDs, dates and qualification references follow the existing recipe
  and world-file contracts.

The Domestic overhaul changes management and presentation around these
cups but does not silently replace their native execution.

### Advanced PoC

The PoC is an isolated FL27 experiment built around:

- Fixed CID 131 and regulation 255.
- Eight named PoC clubs.
- One competition.
- Three fixed rounds.
- Lab-specific compile flags and executable/profile guards.
- PoC-only headers:
  - `tools/native/fl26domestic_poc_register.h`
  - `tools/native/fl26domestic_poc_direct.h`
  - `tools/native/fl26domestic_poc_knockout.h`

It demonstrated that core engine services could create and drive a
competition when the active-master and publication sequence was
controlled directly.

It does not establish generalized participant resolution, arbitrary
dates, multiple cups, Groups, Super Cups or production ownership.

### Consolidated Advanced V1

Consolidated V1 is the generalized source implementation:

- One CID/regulation per Advanced cup.
- Up to 32 cups.
- Up to eight selected divisions per cup.
- Up to 128 clubs.
- Up to eight logical rounds.
- Up to fourteen native kinds.
- Per-cup graph and runner state.
- World-file ownership and execution packets.
- Generic date, category and day hooks.

The generalized source reached B04 but did not complete registration.

## B01 through B04

| Bug | Finding | History and status |
|---|---|---|
| **B01** | Advanced candidate tables were written to the source database path instead of the world’s temporary database | Fixed by `ff7d1d5`, changing `M.write_tables(db, ...)` to `M.write_tables(tmp, ...)` |
| **B02** | The initial consolidated-V1 launch attempted edition 2025 on August 1, 2026 | First-launch log showed “could not initialize edition 2025”; `c6fdefb` added the first-contracted-edition guard |
| **B03** | Native participant refresh supplied packed club handles where canonical database IDs were required | `c6fdefb` applies `selected[i] >> 14`; B03 reached the registration stage, where B04 blocked further execution |
| **B04** | After staging, dating, stage start and `register_all`, the master remained inactive and empty | Unresolved; no source fix or successful live retry exists |

### Why B04 matters

`dr_register()` currently requires an active empty master before the
runner may create fixtures.

The PoC observed the opposite transition:

```text
create fixture and publish round participants
    -> rebuild schedule
    -> active master bit becomes set
```

The generalized runtime expects:

```text
active empty master
    -> create fixture and publish round participants
```

The correct production sequence needs an explicit engineering decision.
The active bit should not be forced without understanding the engine
contract.

The retained B04 evidence is under:

```text
out/domestic-runtime-live-v1/evidence/b04-registration-failure/
```

## Current source versus compiled runtime artifacts

### Current source

The current source includes:

- `c6fdefb` B02/B03 fixes.
- The generalized V1 runtime.
- `fl26join.c` stock-door guard support.
- The latest Lua loader.

No retained DLL has been demonstrated to be built from the exact
`c6fdefb` tree.

### Retained artifacts

| Artifact | SHA-256 | Meaning |
|---|---|---|
| `out/native-v1/fl26swiss.dll` | `3912A34596985CEE44469CEAF29A23FEDED06E7982778E8E385A04E8292FB15A` | GCC V1c artifact used by the unlaunched four-case lab |
| `out/native-v1-zig/fl26swiss.dll` | `0F22D0AAC25B67D6583468E7457D04E4EE5952A4FB8426CFEA32F3CDAEB9A496` | Earliest retained Zig live baseline |
| `out/native-v1-b02/fl26swiss.dll` | `106A6B0217FE222C566881FB578AB6786C637730EBB3D1C20C3A0E54D190A085` | B02 experiment |
| `out/native-v1-b03/fl26swiss.dll` | `DC5ECD3756D67B7F02C78447EC1511478FDB37F376719A17AC9BBE45E6523414` | DLL used for the B04 live attempt |
| Tracked `sider/experimental/fl26swiss.dll` | `80D14A0EA7822722BBC50F825322630A07D1C4D8BAFDD862875CC66064C22803` | Checked-in binary predating the Domestic source changes |
| Tracked `sider/fl26join.dll` | `C1549C2A01069C8C202554659234D0D0FD47BA8ED149401F7EE9247039A268A4` | Checked-in Join binary predating the domestic-door source changes |

The live laboratory selects the B03 DLL, not the current `c6fdefb`
source.

A release or integration build must rebuild and validate both
`fl26swiss.dll` and `fl26join.dll`. The Lua loader, DLLs and world file
must be distributed as one matched capability set.

## Recommended continuation point

The recommended next engineering step is to resolve the intended native
registration/publication sequence before extending the active runtime
scope. This recommendation addresses engineering order, not which
planned features the maintained product should ultimately include.

1. Review B04 against the direct and knockout PoC sequences.
2. Decide whether the active empty master is a valid prerequisite for
   the supported stock registration path.
3. Rebuild the exact current source with the normal supported toolchain.
4. Verify matching Lua/DLL exports and reviewed FL27 executable
   signatures.
5. Relaunch only the isolated `standard-eight` laboratory.
6. Capture opening registration, fixture creation, date vectors,
   Competition Info and the pre-round save.
7. Continue to progression, reload and rollover only after registration
   and fixture creation pass.

Before that sequence, the maintainer should also decide whether the
following source-level findings block release:

- `has_edits()` does not count `advanced_domestic_cups`.
- The UI says “Build disabled” although ordinary knockout V1 contracts
  pass the Build gate.
- Mixed one-leg/then-two-leg rounds can lose later return dates.
- Production scheduling currently receives no external calendar
  commitments.

These are engineering decisions for the next authorized phase. They must
not be presented as already fixed.

## Integration considerations

- Treat `390c54c` as the Domestic series boundary.
- Transfer only the audited 40 commits from `85aa7f3` onward, or the
  approved subset, rather than the full `c2ea7db..c6fdefb` range.
- Review shared-file changes in `leaguebuilder.py`, Cups UI, League
  Editor and the native modules for adaptation to the target release.
- Do not treat the independent `31d769d` checkpoint as a normal branch
  descendant.
- Rebuild both native DLLs; do not ship source without binaries or
  binaries without matching source.
- Keep Classic recipes migration-free.
- Preserve the ID ledger and pinned CID/regulation behavior.
- Require matching loader, DLL and world-file contracts.
- Treat Advanced worlds as FL27-only.
- Do not claim generalized V1 runtime acceptance from PoC evidence.
- Keep experimental laboratories, save profiles, journals and readbacks
  intact until the maintainer has reviewed them.

## Source map

Primary implementation areas:

- Domestic UI:
  - [`tools/modstudio/pages/domestic.py`](../../tools/modstudio/pages/domestic.py)
  - [`tools/modstudio/pages/domestic_widgets.py`](../../tools/modstudio/pages/domestic_widgets.py)
  - [`tools/modstudio/pages/cups.py`](../../tools/modstudio/pages/cups.py)
- Removal and relationships:
  - [`tools/modstudio/pages/cup_removal.py`](../../tools/modstudio/pages/cup_removal.py)
  - [`tools/modstudio/pages/remove_cups.py`](../../tools/modstudio/pages/remove_cups.py)
  - [`tools/modstudio/pages/domestic_links.py`](../../tools/modstudio/pages/domestic_links.py)
- Planning and Builder:
  - [`tools/domestic_participants.py`](../../tools/domestic_participants.py)
  - [`tools/domestic_knockout.py`](../../tools/domestic_knockout.py)
  - [`tools/domestic_rules.py`](../../tools/domestic_rules.py)
  - [`tools/domestic_calendar.py`](../../tools/domestic_calendar.py)
  - [`tools/domestic_groups.py`](../../tools/domestic_groups.py)
  - [`tools/domestic_runtime.py`](../../tools/domestic_runtime.py)
  - [`tools/leaguebuilder.py`](../../tools/leaguebuilder.py)
- World and loader:
  - [`tools/fl26world.py`](../../tools/fl26world.py)
  - [`sider/experimental/fl26swiss.lua`](../../sider/experimental/fl26swiss.lua)
- Native runtime:
  - [`tools/native/fl26domestic_runtime.h`](../../tools/native/fl26domestic_runtime.h)
  - [`tools/native/fl26domestic_knockout.h`](../../tools/native/fl26domestic_knockout.h)
  - [`tools/native/fl26domestic_runner.h`](../../tools/native/fl26domestic_runner.h)
  - [`tools/native/fl26domestic_groups.h`](../../tools/native/fl26domestic_groups.h)
  - [`tools/native/fl26swiss.c`](../../tools/native/fl26swiss.c)
  - [`tools/native/fl26join.c`](../../tools/native/fl26join.c)

## Reading order and handoff documents

Read the documents in this order:

1. [HANDOFF.md](HANDOFF.md) — project state, baselines, blockers and continuation.
2. [FUNCTIONAL_CHANGES.md](FUNCTIONAL_CHANGES.md) — complete user-facing before/after guide.
3. [CHANGELOG_TECHNICAL.md](CHANGELOG_TECHNICAL.md) — source-level
   contracts, architecture and technical change history.
4. [KNOWN_ISSUES.md](KNOWN_ISSUES.md) — consolidated defect and
   investigation register.
5. [RUNTIME_VALIDATION.md](RUNTIME_VALIDATION.md) — validation matrix,
   artifact index and reproduction guidance.
6. [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) — integration strategies,
   compatibility risks and release-readiness checks.

Existing detailed evidence remains authoritative:

- [`domestic-poc01.md`](../developers/fork/domestic-poc01.md)
- [`domestic-runtime-stage1.md`](../developers/fork/domestic-runtime-stage1.md)
- [`domestic-v1-checkpoint.md`](../developers/fork/domestic-v1-checkpoint.md)

The primary unlaunched offline laboratory is:

```text
out/domestic-runtime-lab-v1c/
```

The generalized live attempt and B04 evidence are:

```text
out/domestic-runtime-live-v1/
```

The retained Advanced PoC saves, readbacks and logs are spread across:

```text
out/domestic-poc-lab/
out/advanced-direct/
out/advanced-knockout/
out/advanced-knockout-ci/
out/advanced-knockout-dates/
out/advanced-knockout-rollover/
```
