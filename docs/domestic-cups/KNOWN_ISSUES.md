# Known Issues and Previous Investigations

**Status:** Engineering handoff document  
**Current source:** `c6fdefb`  
**Audit date:** 2026-12-10

## Purpose and classification

This register preserves significant defects, investigations, limitations
and unresolved engineering questions from the Domestic Cups Overhaul.
It intentionally distinguishes facts from hypotheses and unfinished
features.

Classification labels:

| Label | Meaning |
|---|---|
| **Runtime-confirmed defect** | Reproduced in a real FL27 process |
| **Source-confirmed defect** | Confirmed by current source and control flow |
| **Unverified hypothesis** | Plausible cause or consequence requiring further evidence |
| **Implementation limitation** | Known current constraint or missing integration |
| **Resolved historical defect** | A prior defect with a committed or validated correction |
| **Planned functionality** | Intended feature not yet implemented; not a bug merely because it is incomplete |

Evidence levels retain the meanings established in
[HANDOFF.md](HANDOFF.md):

- Source evidence.
- Offline test evidence.
- Compilation evidence.
- Advanced PoC runtime evidence.
- Consolidated V1 runtime evidence.

The generalized Advanced V1 implementation is not runtime-ready.

## Summary register

| ID | Title | Classification | Current status |
|---|---|---|---|
| B01 | Incorrect Advanced database output path | Resolved historical defect | Fixed by `ff7d1d5` |
| B02 | Premature edition 2025 initialization | Resolved historical defect | Source fixed by `c6fdefb` |
| B03 | Packed club handles used as database IDs | Resolved historical defect | Source fixed by `c6fdefb` |
| B04 | Active empty master registration failure | Runtime-confirmed defect / blocker | Open |
| KI-01 | Empty-master participant publication | Unverified hypothesis with source evidence | Open investigation |
| KI-02 | Later two-leg return dates can be lost | Source-confirmed defect | Open |
| KI-03 | Production calendar lacks external commitments | Implementation limitation | Open |
| KI-04 | `has_edits()` omission | Source-confirmed defect | Open |
| KI-05 | UI and Build gate inconsistency | Source-confirmed defect | Open |
| KI-06 | Cross-calendar-year creation restriction | Source-confirmed limitation | Open investigation |
| KI-07 | Date callback can mutate runtime state | Source-confirmed risk | Open investigation |
| KI-08 | Rollover edition-reference consistency | Unverified hypothesis | Review required |
| KI-09 | Timeline and winner recovery semantics | Unverified hypothesis | Review required |
| KI-10 | Incomplete historical bracket presentation | Runtime-confirmed limitation | Open |
| KI-11 | Stale checked-in native binaries | Integration defect | Open |
| KI-12 | Canonical schema documentation gaps | Documentation limitation | Open |
| KI-13 | Current ownership and Build contract restrictions | Known implementation limitations | Intentional current contract |
| KI-14 | Test and documentation drift | Evidence gap | Open |
| KI-15 | UI draw seed range narrower than contract | Source-confirmed limitation | Open |

## B01: incorrect database output path

**Classification:** Resolved historical defect  
**Status:** Fixed in `ff7d1d5`  
**Affected implementation:** Generalized Advanced Builder

### Expected behavior

Staged candidate Competition, Regulation and Entry tables should be written
to the world’s temporary database and copied into the assembled world.

### Observed behavior

The initial implementation wrote the candidate tables to `db`, the source
database directory.

### Reproduction context

This affected Builds that staged Advanced competition rows before world
assembly. It was identified during the transition from the isolated PoC to
the generalized live laboratory.

### Source and root cause

Affected path:

```python
leaguebuilder.build()
```

Incorrect call:

```python
M.write_tables(db, *tables)
```

Correct call:

```python
M.write_tables(tmp, *tables)
```

The cause was a wrong target path, not table-generation logic.

### Investigation and correction

Commit `ff7d1d5` changed the destination to the temporary world database.
The resulting live laboratory world contains the staged Advanced
competition and regulation rows in:

```text
out/domestic-runtime-live-v1/FL27/SiderAddons/livecpk/
Runtime standard-eight/common/etc/pesdb/
```

### Remaining gaps

No dedicated regression named after B01 was found. The staging tests cover
candidate-table output, but B01 is primarily a Build integration path.

## B02: premature edition initialization

**Classification:** Resolved historical defect  
**Status:** Source fixed by `c6fdefb`  
**Affected implementation:** Consolidated V1 native day tick

### Expected behavior

Before the first contracted edition begins, the domestic runtime should
wait rather than initialize an earlier sporting edition.

### Observed behavior

The first generalized live run started on internal day 181. Its European
edition calculation still produced 2025, while the graph expected 2026.

The first-launch log recorded:

```text
domestic runtime -- reg 255 could not initialize edition 2025
```

### Reproduction context

- Isolated FL27 V1 lab.
- `standard-eight` world.
- August 1, 2026 career.
- European-season edition boundary at day 182.
- First runtime tick on day 181.

### Source and root cause

`dr_edition()` correctly applies the European season boundary for match
dates, but the runtime needed an explicit first-contract guard so it did
not attempt to initialize the pre-boundary edition label.

Correction:

```c
if (edition && edition < cup->graph_words[3]) continue;
```

The graph’s word 3 stores the first contracted edition.

### Previous investigation and result

- B02 Zig artifact retained.
- The guard was compiled into the subsequent live candidate.
- The next live run advanced beyond the edition-2025 failure.
- B03 then exposed the packed-ID issue.

### Remaining gaps

- The retained live module was built before the final combined commit.
- No exact matching build of the final `c6fdefb` tree is preserved.
- The guard is in the day tick; date-callback behavior deserves the
  separate review represented by KI-07.

Relevant files:

- [`tools/native/fl26domestic_runtime.h`](../../tools/native/fl26domestic_runtime.h)
- First-launch evidence under `out/domestic-runtime-live-v1/evidence/first-launch/`

## B03: packed club handles used as database IDs

**Classification:** Resolved historical defect  
**Status:** Source fixed by `c6fdefb`  
**Affected implementation:** Native yearly participant refresh

### Expected behavior

The knockout graph should contain canonical database club IDs below
`1 << 18`.

### Observed behavior

`stc_league()` returns native packed club handles. The first generalized
implementation placed those packed values directly into graph words.

### Source and root cause

After optional native draw permutation, `dr_refresh_clubs()` must convert
each packed handle:

```c
words[cursor++] = selected[i] >> 14;
```

The graph and participant resolver expect the resulting canonical DB IDs.

### Previous investigation and result

- B03 Zig artifact retained.
- The source fix was committed with B02 in `c6fdefb`.
- The live B03 run reached native registration.
- The graph/participant-ID rejection no longer stopped the run.

### Remaining gaps

The live B03 artifact does not validate an exact final-source rebuild, and
B04 stopped before any fixture exercised the participant graph end to end.

## B04: active empty master registration failure

**Classification:** Runtime-confirmed defect / Stage 1 blocker  
**Status:** Open  
**Affected implementation:** Consolidated V1 native registration and
fixture-creation handoff

### Expected behavior

After staging, date declaration, `start_stage()` and `register_all()`, the
generalized runtime expects a correctly identified active empty master
before creating fixtures.

### Observed behavior

The B04 live run recorded:

```text
domestic runtime -- accepted staged reg 255 cid 131
domestic runtime -- reg 255 edition 2026 dated with 3 record(s)
reg 255 started (0x141590420 -> 1)
register_all 1
domestic runtime -- reg 255 registration did not establish an active empty master
```

No participants, round records or matches were created.

### Reproduction context

- Retained `out/domestic-runtime-live-v1/` laboratory.
- FL27 `standard-eight` world.
- CID 131 / regulation 255.
- B03 DLL:
  `DC5ECD3756D67B7F02C78447EC1511478FDB37F376719A17AC9BBE45E6523414`.
- The competition contract, date vector and native stage start were
  accepted before the failure.

### Relevant source

- `dr_register()` in
  [`tools/native/fl26domestic_runtime.h`](../../tools/native/fl26domestic_runtime.h)
- `domestic_native_create()` in
  [`tools/native/fl26swiss.c`](../../tools/native/fl26swiss.c)
- `domestic_runtime_tick()`

### Root-cause status

The immediate rejected condition is confirmed:

```c
!(rec[0x305] & 1)
```

The stock registration call does not produce the active master state that
`dr_register()` requires.

The deeper question remains open: whether generalized registration should:

- Establish a different pre-publication state.
- Use the maker/publication sequence before stock admission.
- Or integrate a separate stock registration contract not yet identified.

### Relationship to the PoC

The PoC direct path observed a different order:

```text
inactive empty master
    -> native maker creates one fixture
    -> round participants published
    -> native schedule rebuild
    -> active bit set
```

Its one-shot registration-only probe also left the bit clear after
`register_all`.

The PoC later avoided that stop by using direct fixture creation plus
publication. Consolidated V1 retains a strict active-empty check before
the runner may create anything.

This is the central PoC-versus-generalized architectural discrepancy.

### Previous investigations

1. Empty master loaded correctly in FL27.
2. Stage start was verified.
3. Registration-only probe left the master inactive.
4. Native door tracing identified the active-bit predicate in the stock
   door.
5. A direct maker path proved creation and scheduling could work before
   stock admission in the hard-coded lab.
6. The generalized implementation added a table-driven registration
   sequence.
7. B01–B03 exposed and removed earlier failures.
8. B04 remained at the active-empty requirement.

### Potential continuation paths

These are investigation directions, not accepted solutions:

- Compare the exact stock registration and maker call stack for a shipped
  knockout with the PoC sequence.
- Determine which operation legitimately owns the active-bit transition.
- Review whether the generalized contract needs a separate staged-empty
  state rather than the stock active-empty state.
- Test whether the intended sequence must publish first and only then
  satisfy a later admission check.
- Add a focused lab readback between stage start, registration, first
  maker call, participant publication and schedule rebuild.

### Prohibited conclusion

Do not force the active bit or promote the PoC’s direct sequencing as a
confirmed production solution without further native evidence.

### Remaining evidence gaps

- The exact operation that sets the bit has not been isolated to one call.
- The generalized runtime has no successful registration.
- No exact `c6fdefb` DLL was launched.
- No fixture has been created through the generalized table-driven path.

## KI-01: empty-master participant publication

**Classification:** Unverified hypothesis with source evidence  
**Status:** Open investigation  
**Related to:** B04

### Expected behavior

After a round is staged, the runtime should publish the actual round field
from graph or native fixture evidence.

### Observed source behavior

After `DK_CHANGED`, `domestic_runtime_tick()` builds the next field from:

```c
rec_clubs(rec)
rec_count(rec)
```

The master was initially required to be empty. It is not established that
the native maker populates that master list before this publication call.

### Consequence hypothesis

The runtime may publish an empty list or an incomplete list even after
successfully creating fixtures.

### Evidence status

- Source control flow confirms the dependency on master participant state.
- The B04 live run did not reach creation.
- The PoC manual publication path used known handles directly.
- No isolated runtime reproduction exists.

### Potential continuation

Once registration/fixture creation is solved, inspect the source of the
published field immediately after the first `DK_CHANGED`.

## KI-02: later two-leg return dates can be lost

**Classification:** Source-confirmed defect  
**Status:** Open  
**Affected implementation:** Consolidated V1 native initialization

### Expected behavior

Every round marked as two-legged should receive its `second_day`,
regardless of the first round’s leg count.

### Observed source behavior

`dr_initialize()` assigns return-day values inside:

```c
if (cup->second[0]) {
    ...
}
```

If round one is single-leg and a later round is two-legged,
`cup->second[0]` is zero and later return dates are not applied.

### Reproduction condition

A planned cup with rules such as:

```text
round 1: one leg
round 2: two legs
round 3: one leg
```

produces return-date data in the Builder but leaves later native
`second_day` values unset.

### Root cause

The initialization gate uses the first round as a proxy for whether any
round has a return leg.

### Previous investigation

- Mixed-leg planning is accepted and tested offline.
- Native rule harnesses exercise two-leg behavior, but no end-to-end test
  was found for first-single/later-two-leg initialization.
- B04 blocks live reproduction.

### Potential continuation

Review initialization per round and add a native contract/runner regression
with a single-leg first round and a two-legged later round.

## KI-03: production calendar lacks external commitments

**Classification:** Implementation limitation  
**Status:** Open  
**Affected implementation:** Build-time Advanced scheduling

### Expected behavior

Automatic date allocation should avoid relevant league, continental,
international and existing domestic commitments.

### Observed source behavior

The scheduler supports `Commitment` objects and tests exercise them.

Production `leaguebuilder.build()` calls `world_lines()` without event
commitments. The default commitment list is empty, and capacity is derived
from the modeled cups.

### Consequence

The planner can jointly schedule Advanced cups, maintain internal rest and
dependencies, and use default date templates, but current production does
not prove avoidance of the complete live career calendar.

### Evidence status

- Source-confirmed.
- Offline calendar tests pass with populated commitments.
- PoC passed specific date-vector behavior.
- No generalized V1 calendar integration test exists.

### Potential continuation

Define the authoritative source for league and continental commitments,
connect it to the Builder model and add a Build fixture using the same
calendar information available to live schedules.

## KI-04: `has_edits()` omission

**Classification:** Source-confirmed defect  
**Status:** Open  
**Affected implementation:** Recipe loading and Build eligibility

### Expected behavior

A recipe containing only an Advanced Domestic Cup should count as changed
content.

### Observed behavior

`leaguebuilder.has_edits()` does not inspect
`advanced_domestic_cups`. An in-memory check returned `False` for:

```python
{
    "leagues": [],
    "advanced_domestic_cups": [
        {"kind": "national", "code": "FL_ADV_X", "name": "X"}
    ]
}
```

`load_recipe()` rejects an empty-league recipe when `has_edits()` is false.

### Consequence

A cup-only recipe may be rejected as “the recipe adds no league and changes
nothing,” even though it contains an Advanced request.

### Evidence

- Source-confirmed.
- Reproduced by a pure in-memory Python call with bytecode writes disabled.
- No UI integration test for this exact shape was found.

### Potential continuation

Add `advanced_domestic_cups` to edit detection and add a recipe-loading
round-trip test that does not rely on a custom league.

## KI-05: UI and Build gate inconsistency

**Classification:** Source-confirmed defect  
**Status:** Open  
**Affected implementation:** Advanced plan status versus Build validation

### Expected behavior

User-visible compatibility status should agree with the actual Build gate.

### Observed behavior

The overview displays:

```text
Live compatibility pending · Build disabled
```

However, `require_advanced_domestic_cup_runtime()` returns successfully for
ordinary generated or customized-original V1 knockout requests.

### Consequence

The UI can state that Build is disabled while the source allows a Build that
depends on an unresolved runtime path.

### Evidence

- Source-confirmed.
- The message originates before the final native implementation and was not
  revised with the generalized runtime.
- The exact Build gate was checked directly in source.

### Potential continuation

Decide the intended product/runtime gate and make the label, action state
and Build validation derive from the same condition.

## KI-06: cross-calendar-year creation restriction

**Classification:** Source-confirmed limitation requiring investigation  
**Status:** Open  
**Affected implementation:** `domestic_native_create()`

### Expected behavior

Fixture creation should support any date window accepted by the scheduling
contract, including a fill point in one calendar year and a match in the
next.

### Observed source behavior

The native creator requires:

```c
now / 365 == key.round.day / 365
```

This rejects creation when the current day and fixture day are in different
calendar years.

### Reproduction condition

Reach a fill window before a calendar-year boundary for a fixture scheduled
after it, with the game date on the earlier side.

### Evidence status

- Source-confirmed restriction.
- The intended product/calendar semantic has not been confirmed.
- Generalized V1 is blocked before creation, so no live reproduction exists.

### Potential continuation

Determine whether this condition protects a native scheduling invariant or
was a PoC simplification. Validate any change across European and
calendar-year boundaries before relying on it.

## KI-07: date callback can mutate runtime state

**Classification:** Source-confirmed risk / unverified runtime consequence  
**Status:** Open investigation  
**Affected implementation:** `domestic_runtime_dates()`

### Expected behavior

The date-vector hook should return the required dates without introducing
unsafe or order-dependent runtime lifecycle changes.

### Observed source behavior

`domestic_runtime_dates()` can:

- Initialize a cup graph.
- Create a new edition.
- Retire prior data.
- Change `cleaned_edition`.

This hook may be called outside the normal day-tick sequence.

### Evidence status

- Source-confirmed side effects.
- No confirmed live corruption is established.
- The hook is central to PoC player/calendar routing, so removing all state
  behavior is not automatically safe.

### Potential continuation

Map every caller of the date hook, determine expected thread/order
guarantees, and separate pure date calculation from edition mutation if
needed.

## KI-08: rollover edition-reference consistency

**Classification:** Unverified hypothesis  
**Status:** Review required  
**Affected implementation:** Generic `dr_retire_prior()` and
`dr_new_edition()`

### Concern

The generalized cleanup compares current edition information with dates
derived from round-linked matches. Different lifecycle paths can observe the
cup’s initialized edition before or after update.

### Evidence status

- Source review identifies multiple edition references.
- The hard-coded `9af6658` rollover passed.
- No B04-independent failure has been reproduced in generalized V1.

### Potential consequence

A stale slot could be retained, a current slot could be misclassified as
stale, or cleanup could stop unnecessarily.

### Potential continuation

Add a native test matrix that runs initialization, the first edition,
rollover and recovery with deliberately stale slots for one and multiple
cups.

## KI-09: timeline and winner recovery semantics

**Classification:** Unverified hypothesis  
**Status:** Review required  
**Affected implementation:** Runner recovery, timeline resets and champion
state

### Concern

The generalized runtime resets transient runner state when the Swiss module
detects another timeline. It must reconstruct the correct edition and
winners from native matches without allowing:

- Winners from another career.
- Winners from another edition.
- A partially played round.
- A retained prior champion to stand in for a current result.

### Evidence status

- PoC full-process reload recovered the hard-coded 2026 edition and champion.
- PoC 2027 opening recovered four pending ties without duplicate allocation.
- Those results do not cover multiple cups or generalized timelines.
- No confirmed generalized defect is reproducible because B04 blocks entry.

### Potential continuation

Create save/reload fixtures with two careers, two cups, a completed earlier
edition and a partially played current edition.

## KI-10: incomplete historical bracket presentation

**Classification:** Runtime-confirmed limitation  
**Status:** Open  
**Affected implementation:** Competition Info presentation

### Observed behavior

The PoC completed a seven-match edition. The completed Competition Info
bracket showed only the final, while prior quarter-final and semi-final
results remained recoverable from native match history.

### Impact

Native progression and state are correct for the tested PoC case, but the
user cannot inspect the complete historical bracket through the current
page.

### Evidence

- Advanced PoC runtime-confirmed.
- Native history readback confirmed prior results.
- No generalized V1 presentation test exists.

### Potential continuation

Investigate native bracket pagination or a hosted Competition Info page
using the relevant `lphase`/`lpname` precedents. Preserve this separately
from fixture registration and result correctness.

## KI-11: stale checked-in native binaries

**Classification:** Integration defect  
**Status:** Open  
**Affected implementation:** Release artifacts

### Expected behavior

Checked-in source, Lua loader, `fl26swiss.dll` and `fl26join.dll` should
represent one matched capability set.

### Observed behavior

Source changes exist for both native modules, but no DLL changes are part of
the Domestic commit series.

Tracked hashes:

```text
sider/experimental/fl26swiss.dll  80D14A0EA7822722BBC50F825322630A07D1C4D8BAFDD862875CC66064C22803
sider/fl26join.dll                C1549C2A01069C8C202554659234D0D0FD47BA8ED149401F7EE9247039A268A4
```

Different laboratory artifacts exist, including B03:

```text
out/native-v1-b03/fl26swiss.dll   DC5ECD3756D67B7F02C78447EC1511478FDB37F376719A17AC9BBE45E6523414
```

### Consequence

A release that copies the checked-in binaries will not include the current
source behavior. A release that copies an experimental lab binary without
a matching source build is also unsafe.

### Potential continuation

Rebuild both DLLs from the accepted source revision, verify exports and
engine signatures, and validate the complete Lua/DLL/world set together.

## KI-12: canonical schema documentation gaps

**Classification:** Documentation limitation  
**Status:** Open  

The canonical references do not yet document:

- `advanced_domestic_cups` in `docs/developers/fork/recipe-keys.md`.
- `domestic_owner` in `docs/developers/fork/world-file.md`.
- `domestic_cup` in `docs/developers/fork/world-file.md`.
- Native exports and ABI requirements in the normal module reference.
- The current `has_edits()` and Build-gate behavior.

This handoff package supplies the missing project-level context. Canonical
repository documentation still needs a later integration update.

## KI-13: current ownership and Build contract restrictions

**Classification:** Known implementation limitation, not a bug  
**Status:** Current Stage 1 contract

The current Build gate rejects:

- Groups + Knockout runtime.
- Advanced plans anchored to dynamically generated Classic slots.
- Requests missing complete knockout divisions.

These restrictions preserve historical implementation boundaries. They do
not declare final product scope:

- Groups + Knockout remains planned; UI and planning are implemented and
  native runtime is pending.
- Advanced Super Cups remain planned; research is complete and
  implementation is pending.
- Generated Classic-slot ownership requires a separate verified handoff
  milestone.

Mato may change these implementation boundaries if supported by a safer
design.

## KI-14: test and documentation drift

**Classification:** Evidence gap  
**Status:** Open

### Observed inconsistencies

- Stage 1 documentation records 47 focused tests passing and six skipped.
- The current relevant files contain 66 static `test_*` methods.
- V1 documentation says 114 Domestic workspace assertions; the current
  file contains 113 direct `ok()` checks.
- `test_cups_page.py` contains 55 direct checks.
- No complete log for the exact `c6fdefb` tree was found.

### Interpretation

These counts may reflect different suite selections or revisions. They
should not be treated as proof that current tests fail or pass.

### Remaining gap

A reproducible test manifest should record:

- Exact revision.
- Interpreter and dependency versions.
- Compiler and build command.
- Discovered/passed/skipped/failed counts.
- Artifact hashes.

## KI-15: UI draw seed range narrower than contract

**Classification:** Source-confirmed implementation limitation  
**Status:** Open

The recipe/native contract accepts an unsigned 32-bit draw seed up to
`4294967295`. The current `QSpinBox` exposes a maximum of `2147483647`.

Imported larger seeds remain valid in the recipe, but the GUI cannot enter
the full contract range.

This is a low-level UI/contract consistency issue, not a runtime defect.

## Resolved and investigated PoC incidents

### R01: Advanced player routing failed

**Classification:** Resolved PoC defect  
**Result:** Fixed by native date-vector routing in `94c4b74`.

The opening fixture appeared on the global calendar, but controller 0’s
day schedule was empty. The date-vector hook emitted the required
regulation/kind/leg record, after which the user’s schedule contained the
fixture.

This remains PoC evidence. The generalized date callback is still subject
to KI-07 and B04.

### R02: Advanced cup missing from Competition Info

**Classification:** Resolved PoC defect  
**Result:** Lab-only category correction in `ac34c26`.

The staged cup record was in region 26 while the expected menu category was
region 29. The native category-vector experiment inserted regulation 255 in
the correct caller-owned region and exposed the existing bracket page.

The generalized implementation uses each cup’s display region. Live
generalized presentation remains untested.

### R03: rollover stopped with prior edition records

**Classification:** Resolved for the hard-coded PoC; generalized status
unverified  
**Result:** `9af6658`

Before the fix, the PoC retained 2026 rounds and matches after reaching the
2027 edition. The scoped probe removed three stale round lists and exactly
seven calendar links, preserved historical matches and created the 2027
quarter-finals.

The generalized cleanup differs from this fixed-seven-match implementation.

### R04: stock registration refusal

**Classification:** Investigation completed; generalized use unresolved

The native stock door refused the staged empty master because the active
bit was clear. A direct maker experiment showed that a fixture could be
created and published before stock admission in the lab.

This established the difference between the PoC and generalized sequences,
but did not produce a safe production registration contract.

## Planned functionality awaiting implementation

The following are not defects merely because they are incomplete:

| Capability | Current state |
|---|---|
| Groups + Knockout native runtime | UI and planning implemented; runtime pending |
| Advanced Super Cup formats | Research complete; implementation pending |
| Advanced Super Cup source selection and replacements | Planned/partial research |
| Seeded and regional Advanced draws | Original planned scope; not active in Stage 1 |
| Best Placed Teams and Top N | Original planned scope; dormant resolver only |
| Neutral and custom venue behavior | Original planned scope; not active |
| Generated Classic-slot Advanced ownership | Planning supported; handoff pending |
| League Cup Winner qualification integration | Research/pending |
| Full historical bracket pagination | Presentation work incomplete |

No priority order or final product decision is implied.

## Evidence gaps

- No exact current-source DLL for `c6fdefb`.
- No FL27 launch of current committed source.
- No successful generalized active registration.
- No generalized fixture creation or calendar publication.
- No generalized save/reload or rollover.
- No live Groups or Advanced Super Cup behavior.
- No generalized Random, staggered, mixed-leg or multi-cup runtime test.
- No live multi-cup isolation test in generalized V1.
- No current complete test manifest for the final tree.
- No confirmation that production date allocation sees the full career
  calendar.
- No confirmed resolution for B04, KI-01, KI-08 or KI-09.

## Consultation and continuation principles

- Treat Classic, PoC and generalized V1 as separate evidence classes.
- Do not infer live production behavior from compilation or offline tests.
- Do not classify planned functionality as a defect solely because its
  implementation is pending.
- Do not force native flags or adopt an unverified PoC sequence as a proven
  production fix.
- Preserve Mato’s discretion over final scope, architecture and release
  decisions.

For project status and baseline information, see [HANDOFF.md](HANDOFF.md).
For architecture and source contracts, see
[CHANGELOG_TECHNICAL.md](CHANGELOG_TECHNICAL.md). For user workflows, see
[FUNCTIONAL_CHANGES.md](FUNCTIONAL_CHANGES.md).
