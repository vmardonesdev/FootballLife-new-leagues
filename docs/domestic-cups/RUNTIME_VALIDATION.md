# Runtime Validation History and Evidence

**Status:** Engineering handoff document  
**Current source:** `c6fdefb`  
**Audit date:** 2026-12-10

## Purpose and scope

This document records the runtime validation history for the Domestic Cups
Overhaul. It distinguishes:

- The Classic laboratory control.
- The hard-coded Advanced PoC.
- Consolidated, table-driven Advanced V1.
- Offline planner, UI and native-harness evidence.

The consolidated V1 implementation is not runtime-ready. Its retained
live investigation progressed through B02, B03 and B04:

- B02 exposed premature edition-2025 initialization.
- B03 reached the native registration stage.
- B04 showed that `register_all()` did not establish the active empty
  master required by the generalized runtime.

These were successive findings in the recorded investigation sequence, not
separate successful validation runs. No generalized V1 fixture was
created.

This document does not infer success from compilation, offline tests or
the separate PoC.

## Evidence classification

| Evidence class | Meaning |
|---|---|
| Source evidence | Direct code or data inspection |
| Offline evidence | Python, Qt, generated tables or harnesses with no FL27 process |
| Compilation evidence | A DLL or native test executable exists |
| Classic runtime evidence | The generated Classic control executed in FL27 |
| Advanced PoC runtime evidence | Hard-coded lab implementation executed in FL27 |
| Consolidated V1 runtime evidence | Generalized table-driven implementation executed in FL27 |
| Operator confirmation | A visible game result recorded during a lab checkpoint |
| Unavailable | No retained evidence establishes the result |

These classes are not interchangeable:

- A harness pass does not establish native registration.
- A PoC pass does not establish generalized V1 compatibility.
- A loaded world does not prove that its competition registered.
- A staged date vector does not prove that fixtures were created.
- B03 reaching registration does not prove that registration succeeded.

## Acceptance criteria

Runtime acceptance is divided into separate gates.

### Identity and isolation

- Exact FL27 executable identified.
- Exact laboratory process and overlay identified.
- Independent SteamID/profile routing verified.
- Personal installation and saves untouched.

### Registration

- Correct competition and regulation loaded.
- Expected entrants present exactly once.
- No unintended stock entrants or fixtures.
- Calendar records refer to the correct match IDs and dates.

### Execution

- All expected fixtures can be played or simulated.
- Results populate the next round.
- Champion is derived from the final.

### Recovery

- A full-process restart reloads the same edition.
- Match IDs, dates, participants, results and winner are unchanged.
- No duplicate fixtures are created.

### Rollover

- Prior round slots and calendar links are retired.
- Historical matches remain.
- A new edition allocates a fresh graph and fixtures.

### Isolation safety

- Unrelated leagues and competitions remain unchanged.
- A partial or contradictory write stops the test.
- Closing without saving limits career-save changes, but it does not by
  itself guarantee restoration of external Swiss state, journals,
  overlay/module files or other persistent artifacts. Compare retained
  files with the accepted laboratory snapshot after each run.
- Where a run mutates an external artifact, use the documented laboratory
  controls or verified snapshot copies to restore and re-hash the accepted
  state before continuing.

Passing one gate does not imply passing later gates.

## Laboratory configurations and isolation

### Classic control laboratory

Location:

```text
out/domestic-poc-lab/
```

The launcher is:
[`tools/domestic_poc_lab.ps1`](../../tools/domestic_poc_lab.ps1).

Supported modes:

```text
Prepare
Verify
SeedProfile
VerifyRouting
Launch
ArchiveProfile
SelectIdentity
SelectClassic
```

The Classic lab uses:

- One copied FL27 executable.
- Isolated local Sider and overlay configuration.
- Junctioned read-only game archives.
- A separate Classic profile, recorded as SteamID 20279901.
- Only the generated DomesticPoC overlay.

The retained report records the current executable as FL27 27.1.2 with
SHA-256:

```text
ef263e8533d7bf1470c7e67b33a3ccdb5b31114bdf57ea47c3cb75b6a09642d1
```

The lab readback tools use an exact-process guard so a different executable
or PID is rejected.

### Advanced PoC laboratory

The same lab supports an Advanced identity overlay and a separate profile,
recorded as SteamID 20279902.

The environment omits Fast Forward for the critical registration and early
progression work. Lab-only DLL builds enable PoC code paths through compile
definitions:

```text
DOMESTIC_POC_REGISTER
DOMESTIC_POC_DIRECT
DOMESTIC_POC_KNOCKOUT
DOMESTIC_POC_CI
```

PoC code is isolated in:

- [`tools/native/fl26domestic_poc_register.h`](../../tools/native/fl26domestic_poc_register.h)
- [`tools/native/fl26domestic_poc_direct.h`](../../tools/native/fl26domestic_poc_direct.h)
- [`tools/native/fl26domestic_poc_knockout.h`](../../tools/native/fl26domestic_poc_knockout.h)

The PoC is hard-coded around:

- CID 131.
- Regulation 255.
- The eight `PoC Eight` clubs.
- A fixed knockout graph.

It must not be mistaken for a general-world test.

### Consolidated V1 laboratory

Offline unlaunched laboratory:

```text
out/domestic-runtime-lab-v1c/
```

Live V1 attempt:

```text
out/domestic-runtime-live-v1/
```

The live lab uses the `Runtime standard-eight` world:

- One generated European-season league.
- Eight clubs.
- One generated Advanced League Cup.
- CID 131 / regulation 255 in the retained world.
- Three rounds and seven expected matches.

The B04 evidence records the exact live DLL hash and Sider configuration.

### Isolation limitations

- The isolated labs are the only valid runtime environments for this
  evidence.
- The production installation must not be substituted.
- PoC guard suffixes and SteamIDs reject ordinary production launches.
- Historical profiles and saves must remain intact for review.
- No current evidence permits mounting a generalized Advanced world in a
  normal production profile.

## Classic control results

### Launch and registration

The isolated Classic lab launched successfully. The retained evidence
records:

- FL27 process and Sider launch.
- Local DomesticPoC overlay.
- Native save resolver route.
- Swiss day hook installation.
- Zero target cup fixtures before career creation.

The operator created a 2026 Master League with a PoC Eight club on
August 1, 2026.

### Opening fixtures

The Classic control loaded:

- CID 131.
- Regulation 255.
- Knockout format 3.
- Eight unique clubs.
- Four quarter-final match records.
- Two semi-final and one final record with valid feeder keys.

Match IDs recorded in the readback were:

```text
Quarter-finals: 71020-71023
Semi-finals:    71024-71025
Final:          71026
```

All seven fixtures were single-leg records and appeared exactly once in
their expected calendar buckets.

### Quarter-final progression

All four quarter-finals were simulated. The readback confirmed:

- PoC Eight 01 defeated PoC Eight 04 4–2 in the observed tie.
- All four winners populated the two semi-final records.
- Match IDs, dates and calendar links remained stable across the reloaded
  opening checkpoint.

### Classic validation boundary

The Classic control establishes the stock registration and initial
progression path for this generated cup.

It does not establish:

- Final completion and champion publication.
- Post-final recovery.
- Season rollover.
- Broad Classic regression-free compatibility across all cup shapes.

The Classic laboratory remains valuable as a control, but its coverage
must not be generalized beyond the recorded fixture.

## Advanced PoC progression

### Identity probe

The Advanced identity overlay loaded an inactive empty master:

```text
CID 131
regulation 255
knockout format 3
start year 65535
active bit clear
zero participants
zero rounds
zero matches
```

This proved table loading into the correct master, not registration.

### Registration-only attempt

On August 4, 2026, a one-shot probe called `start_stage(0, 255)`.

Observed result:

- Stage start returned 1.
- The master start year changed to 2026.
- `register_all` was invoked.
- The active bit remained clear.
- Participants, rounds and matches remained empty.

This was the first direct observation of the registration/publication
problem later reproduced in B04.

### Native refusal investigation

Offline disassembly and live tracing identified the stock door’s active-bit
predicate. The stock builder refused the staged empty master.

A separate direct-maker path showed that the engine could create a native
knockout fixture without requiring stock-door admission.

This shifted the PoC from “make `register_all` produce an active empty
master” to “create scoped fixtures and publish participants, then observe
the active-state transition.”

### One direct fixture

The PoC created one single-leg match:

```text
CID 131 / regulation 255
kind 0x2e
match 71352
August 12, 2026, internal day 223
PoC Eight 02 versus PoC Eight 03
```

The global calendar contained exactly one entry for the match. Unrelated
match, round and calendar records passed fingerprint comparisons.

Allocation and scheduling occurred before the active bit was set.
Publishing the round clubs and rebuilding the schedule completed the
transition.

This proved:

- Native fixture allocation.
- Calendar scheduling.
- Match/tie linking.
- Participant publication.
- Schedule rebuild for the test case.

It did not prove normal match progression.

### Eight-club quarter-final batch

The lab then created all four opening ties:

| Tie | Match | Matchup |
|---|---:|---|
| 0 | 71352 | 71581 vs 71589 |
| 1 | 71353 | 71584 vs 71585 |
| 2 | 71354 | 71582 vs 71588 |
| 3 | 71355 | 71583 vs 71586 |

All four appeared once on the global calendar. The user club and seven
opponents were published to the master.

### Player-routing failure

The global calendar contained match 71352, but controller 0’s day schedule
entry was empty.

The runtime was missing a native regulation date-vector record. The pinned
`kc_dates` implementation was used as the comparison point.

### Player-routing correction

A lab-only date hook emitted:

```text
day 223
kind 0x33
leg 2
```

Controller 0 then contained match 71352, regulation 255, kind `0x33`,
single-leg kind 2 and the canonical user club.

The operator independently saw the fixture in the calendar.

Result: **player/calendar routing passed for kind `0x33`**.

Only the first round kind was live-tested in this checkpoint.

### Competition Info failure and correction

The cup was initially absent from the game’s Competition Info list.

Investigation found:

- The staged competition retained prototype region 26.
- The league and expected category used region 29.
- Native category selection read the full live region and omitted the cup
  from the league’s expected category.

The lab-only category-vector correction inserted regulation 255 into the
caller-owned region-29 vector.

The operator confirmed:

- The cup appeared under the expected league category.
- All four quarter-final pairings were visible.
- The existing native round page was sufficient after category exposure.

Result: **PoC Competition Info presentation passed**.

## Complete 2026 PoC result and champion

The operator simulated the user’s opening tie through the normal game
menu. The complete edition then produced:

```text
Quarter-finals: 71352, 71353, 71354, 71355
Semi-finals:    71388, 71389
Final:          71390
Champion:       PoC Eight 06, club 71586
```

All seven matches were played. Every match appeared exactly once in the
calendar.

The champion was derived from the final result and retained in the Swiss
cup-winner state.

### Save and reload

The completed edition was saved in slot 2 (`ML00000001`).

Evidence copies:

```text
out/advanced-knockout-ci/final-ML00000001
out/advanced-knockout-ci/final-fl26swiss-state.bin
```

A full-process restart reconstructed:

- The same seven match IDs.
- The same three round records.
- The same participants.
- The same scores.
- The same calendar links.
- Champion 71586.

Result: **completed-edition full-process reload passed for the PoC**.

The operator also loaded the pre-final slot 1 and manually replayed the
opening tie. Separate snapshots and operator confirmation distinguish the
manual and simulated paths.

## 2027 rollover and stale-record cleanup

### Initial rollover failure

Fast Forward moved the unsaved replay from August 21, 2026 to August 7,
2027.

The runner stopped with:

```text
prior edition records survived rollover
```

The active master still held:

- Three 2026 round records.
- Seven 2026 matches.
- The previous start year.
- No 2027 fixtures.

This established that native season transition alone did not clear the
customized Advanced slots.

### Scoped rollover correction

The lab-only rollover probe followed the pinned `kc_new_edition` model.
Before creating 2027 fixtures it:

1. Reconstructed the 2026 round and champion state.
2. Verified all seven historical match IDs.
3. Verified each stale calendar link occurred exactly once.
4. Removed the seven stale calendar entries.
5. Cleared the three round slot lists.
6. Left all match records unchanged.

Fast Forward then reached August 8, 2027.

Result:

- 2026 results and champion remained.
- Old calendar links were removed.
- 2027 quarter-finals 71356–71359 were created for August 10.
- Each new match appeared exactly once in the calendar.

The opening was saved in slot 3 (`ML00000002`) and reloaded from the title
screen.

Result: **2027 opening save/reload recovered the same four pending ties**.

### Exact stopping point

The operator replayed the four 2027 quarter-finals. The runner created:

```text
Semi-finals 71495 and 71496 on August 25, 2027
```

Both appeared once in the calendar. The seven 2026 historical results
remained recoverable, and none of their old calendar links returned.

Validation stopped there.

Not verified:

- 2027 semi-final results.
- 2027 final.
- 2027 champion.
- A save/reload after the 2027 final.
- A further rollover.

Do not claim that the 2027 PoC final was validated.

### Historical bracket presentation limitation

The completed Competition Info bracket displayed only the final. Earlier
results remained present in native history. Full historical bracket
pagination is a separate unresolved presentation concern.

## Transition to consolidated Advanced V1

### PoC limitations

The successful PoC was intentionally narrow:

- One hard-coded competition.
- One fixed field.
- One fixed graph.
- Lab-only callbacks.
- Hard-coded cleanup.
- Explicit category-vector correction.

### V1 design

Consolidated V1 introduced:

- Table-driven CID/regulation identity.
- Per-cup graph packets.
- Per-cup date vectors.
- Current-division participant refresh.
- Multiple-cup scheduling contracts.
- Generalized Competition Info region handling.
- General runner recovery.
- General rollover cleanup.
- Static Lua/DLL ABI validation.

The V1 source is in `d507f49`, `d3fa44d`, `ff7d1d5` and `c6fdefb`.

No V1 live result can inherit the PoC’s 2026/2027 passes.

## B01–B04 live investigation

### B01: output path

Before `ff7d1d5`, staged candidate tables were written to the source
database path rather than `tmp`.

The correction was:

```diff
- M.write_tables(db, *tables)
+ M.write_tables(tmp, *tables)
```

The live laboratory world subsequently contained the generated
competition/regulation rows.

### B02: edition 2025

First live launch:

```text
domestic runtime -- accepted staged reg 255 cid 131
domestic runtime -- reg 255 could not initialize edition 2025
```

`c6fdefb` added the first-contracted-edition guard:

```c
if (edition && edition < cup->graph_words[3]) continue;
```

The B02 artifact is retained in:

```text
out/native-v1-b02/fl26swiss.dll
```

### B03: packed IDs

After B02, the graph rejected packed native handles. `c6fdefb` converts
them with:

```c
words[cursor++] = selected[i] >> 14;
```

The live B03 artifact is:

```text
out/native-v1-b03/fl26swiss.dll
DC5ECD3756D67B7F02C78447EC1511478FDB37F376719A17AC9BBE45E6523414
```

B03 reached the registration stage. It did not complete generalized
registration.

### B04: active empty master

Observed B04 sequence:

```text
accepted staged reg 255 cid 131
edition 2026 dated with 3 record(s)
reg 255 started (0x141590420 -> 1)
register_all 1
registration did not establish an active empty master
```

Result:

- No participants.
- No rounds.
- No matches.
- Runtime stopped.

The retained DLL is the B03 artifact above. It is not a build of the final
`c6fdefb` tree.

## Offline Python, Qt and native-harness coverage

### Python planner tests

Recorded/current suites cover:

- Ownership and identity.
- Complete-division participant planning.
- Flexible, irregular and staggered brackets.
- Two-leg rules.
- Fixed/random draws.
- Group planning and draws.
- Calendar constraints.
- Runtime packet generation.
- Domestic management and qualification reassignment.

The exact historical run recorded in the Stage 1 documentation should be
treated as a reported result, not independently re-executed in this
documentation phase.

### Qt UI tests

Offscreen scripts cover:

- Domestic selector and splitter layout.
- Search and metadata.
- Creation eligibility.
- Chapter transitions.
- Deferred legacy editor loading.
- Removal review.
- Automatic plan checking.
- Worker retirement.
- Draft retention.

These tests use disposable metadata and do not prove native behavior.

### Native harnesses

Native harnesses cover:

- Ownership declaration and conflicts.
- Stock-door handoff.
- Bracket parsing.
- Isolated and multi-cup runners.
- Interruption and recovery.
- Single- and two-leg fixture reconciliation.
- Rule flags and aggregate result derivation.
- Group qualification.
- Deterministic native draws.
- Packet parsing.

Harness success is not FL27 acceptance.

## Compiler, source and binary provenance

| Artifact | Provenance/use | Status |
|---|---|---|
| `out/native-v1/fl26swiss.dll` | GCC V1c offline lab artifact | Compilation evidence only |
| `out/native-v1-zig/fl26swiss.dll` | Earliest retained Zig live baseline | Pre-B02 runtime development |
| `out/native-v1-b02/fl26swiss.dll` | B02 edition guard experiment | Reached B03 |
| `out/native-v1-b03/fl26swiss.dll` | Live B04 artifact | Registration blocked |
| `sider/experimental/fl26swiss.dll` | Tracked historical binary | Does not match current Domestic source |
| `sider/fl26join.dll` | Tracked historical binary | Does not contain current source build |
| `out/domestic-runtime-lab-v1c/fl26swiss.dll` | Four-world offline lab artifact | No FL27 launch |
| `out/domestic-runtime-live-v1/FL27/SiderAddons/modules/fl26swiss.dll` | Installed B03 DLL for B04 | Matches B03 hash |

Known hashes:

```text
GCC V1c         3912A34596985CEE44469CEAF29A23FEDED06E7982778E8E385A04E8292FB15A
Earliest Zig    0F22D0AAC25B67D6583468E7457D04E4EE5952A4FB8426CFEA32F3CDAEB9A496
B02             106A6B0217FE222C566881FB578AB6786C637730EBB3D1C20C3A0E54D190A085
B03             DC5ECD3756D67B7F02C78447EC1511478FDB37F376719A17AC9BBE45E6523414
Tracked Swiss   80D14A0EA7822722BBC50F825322630A07D1C4D8BAFDD862875CC66064C22803
Tracked Join    C1549C2A01069C8C202554659234D0D0FD47BA8ED149401F7EE9247039A268A4
```

No hash for an exact `c6fdefb` build exists in the retained evidence.

## Validation matrix

| Gate | Classic control | Advanced PoC | Consolidated V1 |
|---|---|---|---|
| Exact isolated launch | PASS | PASS | PASS |
| Empty identity loaded | Not applicable | PASS | PASS |
| Stock registration | PASS | Stock path refused; direct path used | **FAIL at B04** |
| Participant publication | PASS | PASS in direct/knockout PoC | Not reached |
| Fixture creation | PASS | PASS | Not reached |
| Global calendar | PASS | PASS | Date vector staged; no fixture |
| Player schedule routing | PASS | PASS after date-vector fix | Not reached |
| Competition Info | PASS | PASS after category fix | Not reached |
| Full opening round | PASS | PASS | Not reached |
| Winner advancement | PASS | PASS through 2026 final | Not reached |
| Champion retention | Final not tested | PASS for 2026 | Not reached |
| Completed-edition reload | Not tested | PASS | Not reached |
| Next-season cleanup | Not tested | PASS for hard-coded PoC | Generic source unverified |
| Next-edition fixture creation | Not tested | PASS, 2027 quarter-finals | Not reached |
| Next-edition reload | Not tested | PASS for opening | Not reached |
| 2027 semi-final allocation | Not tested | PASS | Not reached |
| 2027 final/champion | Not tested | **NOT TESTED** | Not tested |
| Multiple cups | Not tested | Not tested | Offline lab only |
| Two legs | Not tested | Not tested | Harness only |
| Random draw persistence | Not tested | Not tested | Harness only |
| Groups + Knockout | Existing Classic paths only | Not tested | Runtime pending |
| Advanced Super Cup | Not applicable | Not tested | Implementation pending |

## Artifact index

### Existing detailed reports

- [`docs/developers/fork/domestic-poc01.md`](../developers/fork/domestic-poc01.md)
- [`docs/developers/fork/domestic-runtime-stage1.md`](../developers/fork/domestic-runtime-stage1.md)
- [`docs/developers/fork/domestic-v1-checkpoint.md`](../developers/fork/domestic-v1-checkpoint.md)

### Classic and identity readbacks

- `out/domestic-poc-lab/classic-2026-08-01-open.json`
- `out/domestic-poc-lab/classic-2026-08-01-registration.json`
- `out/domestic-poc-lab/classic-mode-b-2026-09-26.json`
- `out/domestic-poc-lab/advanced-empty-master-startup.json`
- `out/domestic-poc-lab/advanced-empty-master-career.json`
- `out/domestic-poc-lab/advanced-registration-after-load.json`
- `out/domestic-poc-lab/advanced-registration-august-04.json`

### Advanced direct fixture

- `out/domestic-poc-lab/direct-fixture-after-advance.json`
- `out/domestic-poc-lab/direct-fixture-verified.json`
- `out/advanced-direct/direct-fixture-sider.log`
- `out/advanced-direct/before-ML00000000`
- `out/advanced-direct/before-fl26swiss-state.bin`

### Quarter-finals and calendar routing

- `out/domestic-poc-lab/knockout-quarter-finals-open.json`
- `out/domestic-poc-lab/knockout-date-vector-opening.json`
- `out/domestic-poc-lab/knockout-date-vector-presentation.json`
- `out/advanced-knockout/knockout-quarter-finals-sider.log`
- `out/advanced-knockout-dates/knockout-date-vector-sider.log`

### Competition Info and 2026 completion

- `out/domestic-poc-lab/knockout-competition-info-open.json`
- `out/domestic-poc-lab/knockout-quarter-finals-simulated.json`
- `out/domestic-poc-lab/knockout-2026-champion.json`
- `out/domestic-poc-lab/knockout-2026-champion-reloaded.json`
- `out/domestic-poc-lab/knockout-manual-replay.json`
- `out/advanced-knockout-ci/knockout-2026-first-run-sider.log`
- `out/advanced-knockout-ci/knockout-reload-manual-mode-b-sider.log`
- `out/advanced-knockout-ci/final-ML00000001`
- `out/advanced-knockout-ci/final-fl26swiss-state.bin`

### 2027 rollover

- `out/domestic-poc-lab/knockout-2027-rollover-stop.json`
- `out/domestic-poc-lab/knockout-2027-rollover-first.json`
- `out/domestic-poc-lab/knockout-2027-opening-reloaded.json`
- `out/domestic-poc-lab/knockout-2027-quarter-final-results.json`
- `out/advanced-knockout-ci/rollover-fl26swiss-state.bin`
- `out/advanced-knockout-rollover/opening-ML00000002`
- `out/advanced-knockout-rollover/opening-fl26swiss-state.bin`
- `out/advanced-knockout-rollover/rollover-sider.log`

### Consolidated V1

- `out/domestic-runtime-lab-v1c/manifest.json`
- `out/domestic-runtime-lab-v1c/fl26swiss.lua`
- `out/domestic-runtime-lab-v1c/fl26swiss.dll`
- `out/domestic-runtime-lab-v1c-fix1/case-result.json`
- `out/domestic-runtime-live-v1/FL27/SiderAddons/modules/fl26world.txt`
- `out/domestic-runtime-live-v1/FL27/SiderAddons/modules/fl26swiss.lua`
- `out/domestic-runtime-live-v1/FL27/SiderAddons/modules/fl26swiss.dll`
- `out/domestic-runtime-live-v1/evidence/first-launch/sider.log`
- `out/domestic-runtime-live-v1/evidence/b04-registration-failure/sider.log`
- `out/domestic-runtime-live-v1/evidence/b04-registration-failure/fl26join.log`
- `out/domestic-runtime-live-v1/evidence/b04-registration-failure/dll-hash.txt`

### Native artifacts

- `out/native-v1/`
- `out/native-v1-zig/`
- `out/native-v1-b02/`
- `out/native-v1-b03/`
- `out/native-poc01-tests/`
- `out/advanced-direct/`
- `out/advanced-knockout/`
- `out/advanced-knockout-ci/`
- `out/advanced-knockout-dates/`
- `out/advanced-knockout-rollover/`

### External retained profiles

The Classic and Advanced save profiles are outside the repository under
the game’s user save directory. Their repository-relative artifact copies
are listed above where available. The complete external profiles were not
independently copied or audited in this documentation phase.

## Reproduction instructions

These commands are documented for future execution. They were not run in
this phase.

### Offline PoC preflight

```powershell
python tools/domestic_poc_preflight.py --tables <read-only-pesdb> --output out/native-poc01-repro --exe <FL_2027.exe>
```

Use a new output directory. The script rejects an existing destination.

### Advanced offline four-world laboratory

```powershell
python tools/domestic_runtime_lab.py --base <read-only-pesdb> --output out/domestic-runtime-lab-new
```

The output must be a new directory under `out/`. The script copies the
current Lua source and the `out/native-v1/fl26swiss.dll` artifact recorded
by its manifest.

### Retained Classic/Advanced PoC laboratory

```powershell
.\tools\domestic_poc_lab.ps1 -Mode Verify
.\tools\domestic_poc_lab.ps1 -Mode VerifyRouting
```

Starting the game is authorization-sensitive and outside this
documentation phase:

```powershell
.\tools\domestic_poc_lab.ps1 -Mode Launch
```

Identity mode is selected with documented launcher modes rather than by
editing the retained configuration manually.

### PoC registration probe

```powershell
.\tools\domestic_poc_register.ps1 -Mode Enable
.\tools\domestic_poc_register.ps1 -Mode Disable
```

These commands are lab-only. `Disable` restores the retained module
configuration. It does not by itself replace or verify the Swiss state
journal or copied save artifacts. Verify those against the accepted
laboratory snapshot separately.

### Current-source native build

The repository provides:

```text
tools/native/build-swiss.sh
tools/native/build-join.sh
```

The current source has not been rebuilt after `c6fdefb`. A future
validation must verify compiler, hashes, exports and engine signatures
before installation.

## Remaining runtime acceptance requirements

- Resolve or redefine the B04 registration/publication contract.
- Build the exact accepted source revision into matched Swiss and Join
  DLLs.
- Install the matched Lua, DLLs and world in isolation.
- Register the `standard-eight` cup and verify participants.
- Verify exactly four opening quarter-final fixtures and calendar
  placement. Do not require the two semi-finals or final at initial
  registration.
- Verify one user fixture route and Competition Info.
- Simulate the four quarter-finals and verify creation of exactly two
  semi-finals.
- Simulate the semi-finals and verify creation of exactly one final.
- Play or simulate the final and verify champion retention.
- Save, restart and reload the completed edition.
- Verify generalized cleanup and a fresh second edition.
- Verify a completed second edition and reload.
- Test two-leg, staggered, random and multi-cup cases separately.
- Test Groups and Advanced Super Cup only after their implementations are
  ready.

Passing the PoC does not satisfy these generalized requirements.
