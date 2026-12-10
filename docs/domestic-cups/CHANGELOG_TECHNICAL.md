# Technical Changes and System Architecture

**Status:** Engineering handoff document  
**Functional baseline:** `390c54c`  
**Current source:** `c6fdefb`  
**Audit date:** 2026-12-10

## Scope and terminology

This document is an engineering reference for the Domestic Cups Overhaul.
It describes the architecture and significant technical changes, not a
chronological list of commits.

The original planned feature set remains the intended project scope. The
frozen Stage 1 scope is a historical implementation boundary and
development-order decision. It does not prevent Mato from changing the
final implementation, architecture or release scope.

Evidence is classified as follows:

- **Source-confirmed:** directly visible in the current source.
- **Offline-tested:** exercised by Python, Qt or native harnesses without
  an FL27 career.
- **Compiled:** a binary or harness exists; this does not prove runtime
  compatibility.
- **Advanced PoC runtime:** verified in the hard-coded isolated FL27
  laboratory.
- **Consolidated V1 runtime:** the generalized production-shaped path.
  This remains blocked at B04.

The consolidated Advanced implementation is not runtime-ready.

## Previous architecture

At baseline `390c54c`, domestic cup management and execution were split
across existing recipe fields and Classic Builder paths:

- `Game Countries` and `Our Countries` tables edited cup fields through
  checkboxes.
- `leaguebuilder.national_cups()` generated Classic National Cups.
- `mkccup` and the supported League Cup shape generated League Cups.
- `national_cups()` and `gsuper` generated Classic Super Cups.
- The game’s existing regulation, calendar and qualification mechanisms
  remained authoritative.
- There was no generalized per-cup Advanced runtime contract.
- There was no dedicated Domestic selector, explicit Add/Remove workflow,
  Advanced graph packet or domestic ownership declaration.

The overhaul retains these Classic paths. The new architecture surrounds
them with a shared management workspace and adds an optional Advanced
execution model.

## New architecture overview

### Build-time data flow

```text
Recipe JSON
    |
    v
DomesticEditor and Add/Remove UI
    |
    v
leaguebuilder.plan()
    |
    +--> plan_advanced_domestic_cups()
    +--> plan_domestic_participants()
    +--> knockout/group/rules/calendar planners
    |
    v
Build-time ID allocation and ledger pinning
    |
    v
stage_advanced_domestic_cups()
    |
    +--> Competition.bin candidate rows
    +--> CompetitionRegulation.bin candidate rows
    +--> CompetitionEntry.bin candidate rows
    |
    v
domestic_runtime.world_lines()
    |
    +--> domestic_owner line
    +--> domestic_cup line per cup
    |
    v
fl26world.txt in the built world
```

### Runtime data flow

```text
fl26world.txt
    |
    v
fl26swiss.lua
    |
    +--> parse and validate domestic ownership
    +--> parse and validate per-cup execution packets
    +--> resolve matching DLL exports
    +--> arm the stock fixture door when required
    |
    v
fl26swiss.dll
    |
    +--> verify engine signatures
    +--> install day, date and Competition Info hooks
    |
    v
domestic_runtime_tick()
    |
    +--> derive edition
    +--> refresh participants
    +--> initialize graph and round plan
    +--> register the native competition
    +--> read or create fixtures by round
    +--> derive results and winners from native matches
    +--> retain champion state
    +--> retire stale round/calendar links for the next edition
```

### Confirmed design direction

The repository explicitly implements:

- A separate `advanced_domestic_cups` recipe list.
- Stable one-CID/one-regulation ownership per Advanced cup.
- Complete-division annual participant refresh.
- Separate graph, round-plan and runner state per cup.
- Builder-generated runtime packets.
- Native records as the source of truth for fixtures and results.
- Classic and Advanced coexistence in one world contract.

The rationale for some lower-level choices is inferred from the
implementation. Those cases are identified below.

## Before/after architecture comparison

| Concern | Baseline `390c54c` | Current architecture |
|---|---|---|
| Cup management | Two dense checkbox tables | Domestic workspace with lazy editors and shared drafts |
| Cup model | Classic recipe fields | Classic fields retained; optional Advanced request objects |
| Identity | Classic cup registration and copied regulation | Explicit original/generated owner plus stable CID/regulation |
| Participant model | Classic cup expansion and field rules | Advanced complete-division cohorts and annual refresh |
| Bracket definition | Shipped cup-shaped regulations | Versioned graph payload and per-cup runner |
| Rules | Native prototype behavior | Explicit per-round rule flags |
| Draw | Country/Classic cup behavior | Fixed or deterministic Random Advanced draw |
| Dates | Copied calendar definitions and overrides | Planner output encoded by native date vectors |
| Runtime state | Existing Classic/native competition state | `domestic_runtime_cup`, graph and runner per cup |
| Persistence | Native competition records | Native matches/results plus Swiss winner state |
| Rollover | Existing annual competition behavior | Scoped stale round/calendar retirement plus graph refresh |
| Removal | Individual checkbox edits | Reviewed staged removal and qualification reassignment |

## Domestic UI architecture

### Main components

- `Cups` owns the tabbed Builder page and lazy section lifecycle.
- `DomesticEditor` owns the Domestic tree, selection, drafts, planning
  checks, creation, removal and Advanced editor.
- `AddCupDialog` resolves country, type, mode and host eligibility.
- `FormatSwitchDialog` confirms Classic/Advanced conversion.
- `RemoveCupsDialog` provides searchable bulk selection and dependency
  review.
- `LeagueDomesticLinks` presents cup relationships from the League
  Editor.

Relevant files:

- [`tools/modstudio/pages/cups.py`](../../tools/modstudio/pages/cups.py)
- [`tools/modstudio/pages/domestic.py`](../../tools/modstudio/pages/domestic.py)
- [`tools/modstudio/pages/domestic_widgets.py`](../../tools/modstudio/pages/domestic_widgets.py)
- [`tools/modstudio/pages/remove_cups.py`](../../tools/modstudio/pages/remove_cups.py)
- [`tools/modstudio/pages/domestic_links.py`](../../tools/modstudio/pages/domestic_links.py)

### Draft and editor lifecycle

`DomesticEditor` stores only relevant detached values:

- Advanced request baseline and draft.
- Competition name/logo identities.
- Pending removal plan.
- UI view state.
- Checked-plan caches.

The legacy `GameCupsEditor` and `OurCupsEditor` are mounted lazily when a
Classic leaf is selected. This avoids materializing all table widgets
when opening the page.

The page captures drafts under the project key so switching projects does
not silently discard unapplied edits. On close, `Cups.retire_domestic()`
marks the editor retired and stops its timer, allowing outstanding
workers to finish without publishing stale results.

### Planning UI

The Advanced editor is divided into:

- Basics.
- Participants.
- Rounds & Rules.
- Calendar.

An automatic single-shot timer checks the plan after edits. Results are
accepted only if:

- The project object is unchanged.
- The base table path is unchanged.
- The editor revision matches.
- The project generation matches.
- The table input stamps still match.

The UI reuses a previous plan when its shape and validation inputs have
not changed.

## Classic bookkeeping and compatibility

Classic persistence remains in:

- `game_cups`
- `leagues[].cup`
- `leagues[].supercup`
- `leagues[].league_cup`
- associated name, logo, date and participation fields

`CupEditor` serializes widget state and applies only dirty fields. It
detects external context changes and refuses blind overwrite.

The new explicit workflows update these existing fields rather than
introducing a second Classic model:

- `create_legacy()` selects an existing eligible Classic slot.
- `Remove Cups` clears the same underlying fields after review.
- League renaming continues to update cup ownership references.

Compatibility consequence: the Classic recipe architecture and existing
field contracts are preserved, and migration is not required by design.
This is preservation of the established architecture, not proof of
regression-free compatibility across every Classic cup shape or future
upstream release. Advanced state is additive and does not replace the
Classic source fields except for an intentionally converted original
National Cup.

## Recipe schema

The recipe remains a top-level JSON object. Advanced cups are stored in:

```json
{
  "advanced_domestic_cups": [
    {
      "kind": "league",
      "code": "FL_ADV_LAB8",
      "name": "Runtime Lab8",
      "format": "knockout",
      "divisions": [
        {"added": "Runtime League"}
      ],
      "draw": {"method": "fixed"}
    }
  ]
}
```

Supported identity forms are:

### New generated competition

```json
{
  "kind": "national | league",
  "code": "FL_ADV_*",
  "name": "Competition name",
  "logo": "optional world-relative picture"
}
```

### Supported original National Cup

```json
{
  "kind": "national",
  "code": "SHIPPED_CUP_CODE",
  "original": {
    "cid": 56,
    "reg": 68
  }
}
```

### Generated Classic-slot anchor

```json
{
  "kind": "national | league",
  "code": "FL_ADV_C*",
  "classic": {
    "source": "game | ours",
    "host": 67
  }
}
```

The anchor form is planning-supported but rejected by the current
production runtime gate.

### Planning fields

| Field | Meaning |
|---|---|
| `format` | `knockout` or `groups_knockout` |
| `divisions` | Ordered original/added division sources |
| `entry_round` | Staggered entry round for a division |
| `round_rules` | Per-round legs and tie-break policy |
| `draw` | Draw method and optional seed |
| `group_stage` | Group legs and qualifiers |

`round_dates` and `group_dates` exist in earlier experimental recipes but
are rejected by current Stage 1 validation.

### Plan enrichment

`plan_advanced_domestic_cups()` resolves ownership and creates an
intermediate Advanced cup plan. `plan_domestic_participants()` adds:

- `display_region`
- `european`
- resolved division regulation/CID/club count
- `participant_count`
- `knockout` or `groups_plan`
- normalized rules and draw settings

The Build plan records stable IDs later in `cup_ids` and preserves the
recipe form under `settings` for round-trip reconstruction.

Relevant functions:

- `RECIPE_SETTINGS`
- `plan_advanced_domestic_cups()`
- `plan_domestic_participants()`
- `recipe_from_plan()`

Relevant file:
[`tools/leaguebuilder.py`](../../tools/leaguebuilder.py).

## Competition identity and ownership

The UI distinguishes:

- Original game competition.
- Generated Classic competition.
- Standalone Advanced competition.
- Original competition customized in place by Advanced.

### Original in-place ownership

The cup retains:

- Original CID.
- Original regulation ID.
- Original competition code and name.

At staging:

- The regulation’s stock team-count field is cleared.
- Stock CompetitionEntry rows for that CID are removed.
- The staged candidate tables keep all unrelated rows.
- Runtime ownership declares `suppress_stock: true`.

### Generated ownership

The cup receives:

- A unique `FL_ADV_*` code.
- A new competition ID.
- A new regulation ID.
- Empty candidate competition/regulation rows based on the
  `BELGIUM_CUP` prototype.
- Runtime ownership with `suppress_stock: false`.

Relevant functions:

- `plan_advanced_domestic_cups()`
- `stage_advanced_domestic_cups()`
- `fl26world.domestic_owner_line()`

The architecture deliberately uses one regulation per cup. The runner
allocates native round kinds within that regulation rather than spending
one regulation per round.

Status: **implemented and offline-tested; generalized runtime blocked at
B04**.

## CID and regulation allocation

### Generated IDs

`advanced_domestic_ids()` derives ledger keys:

```text
advanced:<competition code>
```

It uses the existing free competition/regulation pools and excludes:

- Current legacy cup IDs.
- IDs owned by other current or previous cups.
- IDs marked as spent by the ID ledger.
- Existing original/Advanced owners.

When a previous `advanced:<code>` pair exists, the cup pins and reuses it.
A pin is rejected if the pair is no longer free or consistent.

### Original IDs

Original in-place Advanced cups do not allocate a new pair. They must
match exactly one existing competition row and one regulation row with:

- Matching code.
- Matching CID.
- Matching regulation ID.
- Knockout type.
- A stock field larger than two clubs.

The staged candidate preserves those IDs while changing ownership.

### Ledger integration

`leaguebuilder.build()` records each Advanced pair in:

```json
{
  "cup_ids": {
    "advanced:FL_ADV_EXAMPLE": {
      "cid": 131,
      "reg": 255
    }
  }
}
```

Later Builds use `prev_cup_ids` and `id_spent` to prevent silent ID reuse.
Generated cup identity therefore follows the same stability policy as
other generated competitions.

Status: **implemented and offline-tested**.

## Participant resolution

The Advanced participant pipeline has two stages.

### Build-time selection

`selected_cohorts()` in `domestic_runtime.py`:

- Reads the current membership stored in the staged
  CompetitionEntry tables.
- Requires the exact planned club count.
- Removes no duplicates silently.
- Preserves division order.
- Constructs the first-edition graph.

### Runtime annual refresh

`dr_refresh_clubs()` in `fl26domestic_runtime.h`:

- Iterates the configured division regulations.
- Reads the expected number of clubs through `stc_league()`.
- Rejects short fields and duplicates.
- Preserves each division’s entry round.
- Applies the random draw within entry bands when configured.
- Converts packed native handles to canonical IDs with `>> 14`.

The dormant `domestic_participants.select_participants()` retains Top N and
Best Placed logic for research and compatibility, but current Stage 1 UI
and Build validation select complete divisions.

Status: **complete-division path implemented and offline-tested; native
annual refresh not validated in generalized V1**.

## Flexible and staggered knockout planning

### Bracket generation

`plan_knockout(count)` creates:

- Mirrored seed positions.
- Automatic byes.
- One tie count per round.
- Winner references into the following round.

`plan_cohort_knockout()` supports divisions entering in different rounds:

- Earlier survivors are carried ahead of new arrivals.
- The planner searches the shortest complete sequence of played rounds.
- Native kind and round limits are enforced.

### Graph encoding

`cohort_payload()` produces a versioned graph:

- Version 1: up to 48 clubs, six rounds, one entry band.
- Version 2: adds per-club entry rounds.
- Version 3: permits up to 128 clubs, eight rounds and multi-kind rounds.

Relevant files and functions:

- [`tools/domestic_knockout.py`](../../tools/domestic_knockout.py):
  `plan_knockout`, `plan_cohort_knockout`, `cohort_payload`
- [`tools/native/fl26domestic_knockout.h`](../../tools/native/fl26domestic_knockout.h):
  `dk_init`, `dk_pair`, `dk_result`, `dk_champion`

### Native limits

```text
DK_MAX_CLUBS          128
DK_MAX_ROUND_TIES      16
DK_MAX_CHUNKS           4
DK_MAX_ROUNDS           8
DK_MAX_KINDS           14
```

Status: **implemented and covered by offline native harnesses; no
generalized V1 live progression**.

## Groups + Knockout planning and qualification

Groups + Knockout remains an original planned feature. The current UI and
planning implementation support:

- Four clubs per group.
- Derived group count.
- One or two round-robin cycles.
- One or two qualifiers per group.
- Automatic knockout byes.
- Random, Seeded and Division Balanced allocations.

Relevant functions:

- `plan_groups()`
- `draw_group_clubs()`
- `groups_payload()`
- `dg_init()`
- `dg_qualify()`
- `dg_progress()`
- `domestic_group_init()`
- `domestic_group_read()`

The native helpers include group fixture generation, standings ordering by
points, goal difference, goals scored and stable club identity, and the
qualifier handoff into the knockout runner.

However, production Build intentionally rejects `groups_knockout` at this
checkpoint. No production caller invokes the native group runtime.

Status: **UI and planning implemented; native runtime pending; not
runtime-validated**.

## Round rules and draw algorithms

### Rules

`domestic_rules.round_rules()` normalizes one record per round:

- One or two legs.
- Automatic home/away order.
- Extra time followed by penalties.
- Direct penalties.
- Penalties required for a level tie.

`rule_flags()` maps the normalized settings into native bits:

```text
explicit, reverse, neutral, extra time, penalties
```

The Stage 1 UI exposes only the supported subset.

### Fixed draw

The fixed draw preserves participant order. Annual graph rebuilding keeps
the same bracket shape while refreshed division membership determines the
new field.

### Random draw

Builder-side ranking uses SHA-256 over:

```text
seed:club
```

Native ranking uses a stable 64-bit mixer over:

```text
seed, edition, club
```

These are separate algorithms and are not established to produce identical
orders:

- The Python path does not include edition.
- The native path includes edition.
- The native path operates on the native club values returned by
  `stc_league()` before conversion to canonical IDs.
- `dr_refresh_clubs()` applies the native permutation during runtime
  initialization for the first and every subsequent edition.

The Python path supplies Build planning and graph-packet construction. The
native refresh is the authoritative participant-order path for runtime
execution. Neither implementation should be used to predict the exact
opponent ordering of the other without a dedicated equivalence test.

Native same-edition replay and next-edition redraw are offline-tested.
Generalized V1 save/load persistence of those draws remains unverified.

Status: **offline algorithms and native draw harnesses pass; persistent
live draw replay remains unverified in generalized V1**.

## Calendar allocation

The calendar model contains:

- Season start/end.
- European versus calendar-year boundaries.
- Per-round and per-leg events.
- Club sets affected by each event.
- Match counts.
- Dependencies between legs and rounds.
- Preferred dates and optional windows.

`schedule_cups()`:

- Enforces daily calendar capacity.
- Enforces at least three days between a club’s events.
- Traverses event dependencies.
- Searches near preferred dates.
- Distinguishes exhausted search from a proved conflict.
- Allocates multiple cups jointly.

`domestic_runtime.runtime_dates_many()` converts scheduled absolute dates
to per-round native records:

```text
(day of year, return day, fill day, rule flags)
```

### Current integration limitation

The production Build call to `world_lines()` supplies no league or
continental commitments. Scheduler support for commitments exists and is
tested, but the production integration currently schedules Advanced cups
against the modeled cups and default date templates rather than a
complete loaded-career calendar.

Status: **planner implemented and offline-tested; production commitment
integration incomplete; generalized V1 dates not live-accepted**.

## Database table staging

The Build process uses a temporary database rather than writing candidate
tables back into the source table directory.

`stage_advanced_domestic_cups()`:

1. Loads competition, regulation and entry tables.
2. Validates planned division IDs and memberships.
3. Allocates or verifies generated IDs.
4. Appends empty generated competition/regulation rows.
5. Removes stock entries for original in-place replacements.
6. Clears the original regulation’s stock team count.
7. Returns modified candidate byte arrays and ownership declarations.

`mkleague.add_league()` was also hardened to support an empty entry table
when appending the first generated competition pair.

After staging, `leaguebuilder.build()` writes the candidate tables to the
world’s temporary database using:

```python
M.write_tables(tmp, *tables)
```

The original B01 bug used the source database path instead.

Status: **implemented and offline-tested; no exact `c6fdefb` runtime
artifact**.

## World-file contracts

Advanced worlds add two line types.

### Ownership line

```text
domestic_owner 1 <count> <cid>:<reg>:<suppress>,...
```

Example from the retained laboratory:

```text
domestic_owner 1 1 131:255:0
```

Fields:

- Contract version `1`.
- Number of claims.
- Competition ID.
- Master regulation ID.
- `suppress_stock` flag.

The writer sorts claims by regulation and rejects duplicate CIDs.

### Per-cup execution packet

```text
domestic_cup data=<uint32>,...
```

Header layout:

```text
DR_VERSION, cid, reg, display_region, associated_league_reg,
european, rounds, divisions, draw_random, draw_seed
```

Then:

```text
division_reg, selected_club_count, entry_round
...
first_day, return_day, fill_day, rule_flags
...
graph_payload
```

The live standard-eight world contains:

```text
domestic_cup data=2,131,255,29,11,1,3,1,0,0,...
```

This identifies contract version 2, CID 131, regulation 255, region 29,
league regulation 11, European mode, three rounds and one division.

The graph payload begins with:

```text
graph_version, cid, reg, first_edition, club_count, clubs...
```

Older world readers may skip unknown line kinds, but an Advanced world
still requires the matching loader, DLL and ownership support. Unknown
line skipping is not a runtime compatibility guarantee.

The canonical [`docs/developers/fork/world-file.md`](../developers/fork/world-file.md)
currently does not document these lines. This is an integration
documentation gap.

## Lua loader integration

The loader is:
[`sider/experimental/fl26swiss.lua`](../../sider/experimental/fl26swiss.lua).

Relevant functions:

- `parse_domestic_owners()`
- `read_world()`
- `declare_domestic_owners()`
- `declare_domestic_cups()`
- `arm_domestic_door()`
- `m.init()`

The loader:

- Rejects duplicate or malformed ownership contracts.
- Requires one runtime cup packet per owner claim.
- Rejects ownership conflicts with league, continental, preliminary,
  special-cup or indexed competition registrations.
- Calls ownership/cup exports before installing hooks.
- Requires the Join guard only when stock replacement is requested.
- Fails before installation when a required ABI is missing or rejected.

The native DLL rejects incomplete declarations with status
`DOMESTIC_STAGED_ONLY` (`93`), preventing hook installation from a partial
domestic contract.

## Native DLL exports and ABI contracts

Primary exports:

| Export | Role |
|---|---|
| `fl26_swiss_domestic_owners` | Process-bound CID/regulation ownership registry |
| `fl26_swiss_domestic_cups` | Validate and register per-cup runtime packets |
| `fl26_swiss_domestic_door` | Validate and confirm one-use stock-door replacement handoff |
| `fl26_join_domestic_guard` | Attach the domestic door callback in `fl26join.dll` |
| `fl26_swiss_install` | Verify code signatures and install runtime hooks |

The loader and DLL contracts cover:

- Ownership ABI.
- Execution-packet ABI.
- Join-door ABI.
- Native code signatures.

The runtime registry is process-wide. Switching to a different owned
domestic world requires a new process.

Status: **ABI parsing and initialization are runtime-exercised by the PoC
and B03/B04; full generalized installation remains blocked**.

## Native registration and fixture creation

### Registration

`dr_register()`:

1. Requires the regulation to exist.
2. Reuses an existing competition with matches.
3. Calls `start_stage(0, reg)`.
4. Clears unexpected participants.
5. Calls the engine `register_all` routine.
6. Requires the correct CID, active master bit and zero matches.

### Fixture creation

`domestic_native_create()`:

1. Requires a loaded, dated, active master.
2. Finds free calendar and match capacity.
3. Resolves canonical clubs to packed native handles.
4. Calls the engine’s native knockout maker.
5. Verifies the created tie and match.
6. Publishes participants.
7. Schedules the match through the native calendar helper.

### Current conflict

The PoC direct path observed:

```text
start inactive empty master
    -> create first fixture
    -> publish round clubs
    -> rebuild schedule
    -> active master bit set
```

The generalized `dr_register()` currently requires the active bit before
fixture creation:

```text
start/register
    -> require active empty master
    -> create first fixture
```

B04 shows that the observed stock registration call does not satisfy this
second sequence. The correct production transition remains unresolved.

Do not force the active bit or adopt an unrelated PoC workaround as a
confirmed solution without further investigation.

## Round progression and result recovery

`dk_step()` reconciles one complete round at a time:

- Resolve pairings from entrant IDs or prior winners.
- Read all expected ties.
- Require native status, date, participants and score consistency.
- Reject orphan or duplicate fixtures.
- Derive a winner from aggregate/extra-time/penalty evidence.
- Advance only after all feeder results are complete.
- Create missing fixtures and read back before proceeding.

`dk_recover()` rebuilds runner state from native records after a fresh
process or load and rejects inconsistent recovered history.

Native-created failures do not become success merely because the maker
returned a value; all creation is followed by readback.

Status: **offline runner harnesses pass for interruption, completion,
isolation, two legs and both match-ID widths; generalized V1 live
progression is blocked at B04**.

## Competition Info integration

`domestic_runtime_category()` intercepts the native domestic category
vector and appends a cup regulation when:

- Its display region matches.
- The native master has the expected CID.
- The master is active.
- The phase mask is not an excluded special case.
- The native vector-push signature matches.

The PoC initially appeared in region 26 while its league and expected menu
category were in region 29. A lab-only category correction proved that the
existing native bracket page could display the cup once the regulation
was visible in the correct category. The general implementation uses the
cup’s display region rather than relying on the prototype region.

Status: **PoC category presentation passed; generalized V1 has not reached
Competition Info because B04 blocks registration**.

## Save/load recovery and persistence

There is no separate Advanced runtime journal for fixture identity.

On a fresh process or save load:

- The world file recreates the static cup contracts.
- The native competition records recreate participant, fixture and result
  evidence.
- A new graph and runner are built in memory.
- The runner reconciles repeated native records.
- Timeline changes reset transient runtime state.

The Swiss state file retains existing final-table, cup-winner and related
season data used by the wider module.

This design makes native save data authoritative for:

- Match IDs.
- Dates.
- Participants.
- Scores and deciders.
- Winners.

The no-separate-journal design is the intended persistence model. The
hard-coded PoC passed a completed-edition full-process reload and a 2027
opening reload. Consolidated V1 has not passed equivalent live recovery,
so fixture, winner and draw persistence there remain intended/offline
guarantees rather than live-validated ones.

## Champion retention

When the runner completes:

- `dk_champion()` returns the final winner.
- The runtime updates the existing Swiss cup-winner registry for the cup’s
  regulation.
- The winner is stored through the existing `state_store()` path.

This reuses the wider module’s persistence mechanism rather than
introducing a second champion data store.

Status: **PoC runtime-confirmed for the hard-coded 2026 cup; generalized V1
unverified**.

## Annual membership refresh and season rollover

### Edition identity

`dr_edition()` derives the sporting edition from the game date:

- Calendar-year competitions use the current year.
- European-season competitions switch at day 182.

The first contracted edition is stored in graph word 3.

### Membership refresh

Each initialize/rebuild cycle reads current division membership through
`stc_league()`. Promotion and relegation therefore change the next
edition’s field without changing competition identity.

### Cleanup

`dr_retire_prior()`:

- Finds round slots owned by the cup.
- Determines whether their linked matches belong to an older edition.
- Verifies unique calendar membership.
- Removes stale calendar links.
- Clears stale round slots.
- Leaves historical match records intact.

`dr_new_edition()` retires old slots, clears in-memory graph/runner state
and initializes the next edition.

The hard-coded `9af6658` PoC variant retired three round lists and seven
specific calendar links, preserved 2026 history, created 2027
quarter-finals, and recovered them after save/reload.

Status: **hard-coded PoC rollover verified; generalized cleanup source
exists but is not live-accepted**.

## Removal, dependencies and qualification reassignment

The Domestic editor resolves removals before changing drafts:

- Dependent Super Cups are included.
- Intercontinental replacement references block removal.
- Cinematic references block removal.
- Legacy cup-winner references are reassigned where possible.
- Lower-division participation is cleared only through an unambiguous
  named chain.

`qualification_reassignments()`:

- Finds National Cup Winner places.
- Finds the associated qualification source.
- Finds the first eligible unused league positions.
- Replaces cup-winner rank 0 with those positions.
- Preserves destination competition.
- Preserves preliminary markers where applicable.
- Preserves CONCACAF v3 entry stages.
- Validates the resulting qualification model.

The staged plan is rechecked at Apply time. Cup removal and related
qualification edits share one Undo transaction.

Status: **implemented and offline-tested; no live qualification-career
validation**.

## League Editor integration

`LeagueDomesticLinks` derives saved relationships without running Builder:

- National Cup
- League Cup
- Super Cup
- Advanced versus Classic mode
- Original versus custom origin
- Division participation/entry relationship

The panel opens the exact Domestic competition and refuses navigation
while League Editor changes are dirty.

`rename_in()` follows Domestic references:

- `classic.host`
- `divisions[].added`

Builder validation prevents bypassing removal dependencies by directly
unticking a linked cup in League Editor.

Status: **implemented and offline-tested**.

## Advanced PoC versus generalized runtime

| Concern | Advanced PoC | Consolidated Advanced V1 |
|---|---|---|
| Cup identity | Hard-coded CID 131/regulation 255 | Allocated or original per-cup pair |
| Field | Eight named clubs | Complete divisions, up to 128 clubs |
| Cup count | One | Up to 32 |
| Shape | Fixed three-round bracket | Flexible/staggered/multi-kind graph |
| Rules | Single-leg PoC defaults | Per-round single/two legs and explicit tie rules |
| Draw | Fixed | Fixed or annual Random |
| Dates | Lab-specific callback/vector | Generic per-cup runtime packet |
| Registration | Direct PoC sequencing | Generalized `dr_register()` |
| Competition Info | Lab-only region vector correction | Generic region-based category exposure |
| Rollover | Hard-coded seven-record cleanup | Generic owned-slot retirement |
| Runtime status | Accepted through 2027 quarter-finals and semi-final allocation | Blocked at B04 |

The PoC is the authoritative demonstration of specific native engine
services. It is not evidence that the table-driven generalized contract is
accepted.

The most important architectural difference is the active-master sequence:

- The PoC deliberately created and published a fixture while the master
  was inactive, then observed the bit transition after schedule rebuild.
- Generalized V1 requires an active empty master before fixture creation.

This difference is the core B04 investigation boundary.

## B01 through B03 technical corrections

### B01: database output path

Before `ff7d1d5`, Build wrote staged candidate tables to `db`, the source
database directory. The correct destination is `tmp`, the world being
assembled.

Correction:

```diff
- M.write_tables(db, *tables)
+ M.write_tables(tmp, *tables)
```

Result: generated Advanced competition rows appear in the built world’s
database rather than contaminating or failing to update the source copy.

Status: **resolved in source; incorporated into the live laboratory**.

### B02: premature edition initialization

The first generalized live launch ran on day 181. Its European edition
calculation still produced 2025, while the planned first graph edition
was 2026. Initialization failed before the contractual season boundary.

Correction in `c6fdefb`:

```c
if (edition && edition < cup->graph_words[3]) continue;
```

Result: the day tick waits for the first contracted edition instead of
failing or initializing an earlier edition.

Status: **source fix committed; the retained B02 Zig artifact documents
the investigation; no exact matching build of `c6fdefb` was preserved**.

### B03: packed native club IDs

`stc_league()` returns native packed club handles. The graph contract
requires canonical database IDs below `1 << 18`.

Correction in `c6fdefb`:

```c
words[cursor++] = selected[i] >> 14;
```

This conversion occurs after any native draw permutation and before
constructing the knockout graph.

Status: **source fix committed; B03 reached the B04 registration check**.

## Test architecture and evidence boundaries

The implementation has several test layers.

### Python planner and management tests

Relevant suites include:

- `test_advanced_domestic_cups.py`
- `test_domestic_participants.py`
- `test_flexible_knockout.py`
- `test_domestic_groups.py`
- `test_domestic_calendar.py`
- `test_domestic_management.py`
- `test_domestic_runtime.py`
- `test_domestic_owners_lua.py`

They cover identity, staging, participants, graph shapes, calendars,
rules, draws, group plans, ownership and draft behavior.

### Qt UI tests

- `test_domestic_workspace.py`
- `test_cups_page.py`
- related League Editor sections

They use disposable metadata and do not prove live native behavior.

### Native harnesses

- `test_domestic_owners.c`
- `test_domestic_door.c`
- `test_domestic_knockout.c`
- `test_domestic_runner.c`
- `test_domestic_rules.c`
- `test_domestic_groups.c`
- `test_domestic_draw.c`
- `test_domestic_runtime.c`

They use fake native layouts or isolated harness state.

### PoC runtime

The retained PoC laboratory provides the only accepted Advanced native
evidence. It covers:

- One direct fixture.
- An eight-club quarter-final batch.
- Player/calendar routing.
- Competition Info.
- 2026 completion and champion.
- Reload.
- 2027 cleanup, opening, reload and quarter-finals.
- 2027 semi-final allocation.

It does not cover the 2027 final, generalized table-driven runtime,
Groups or Advanced Super Cups.

### Generalized runtime

The B03/B04 laboratory proves:

- The world packet loads.
- Ownership/cup ABI calls are accepted.
- 2026 dates are produced.
- Stage start succeeds.
- `register_all` is called.

It then fails at the active-empty-master requirement. No participants or
fixtures are created.

No current complete test log proves the exact `c6fdefb` tree, and this
documentation phase did not rerun stateful suites.

## Compatibility implications

- Recipes without `advanced_domestic_cups` retain the Classic
  architecture and are expected to use the existing Classic behavior.
- Existing Classic cup IDs and qualification references remain on Classic
  paths.
- Original in-place Advanced conversion retains the shipped identity.
- Generated Advanced IDs are pinned through the ledger.
- Pre-freeze experimental fields are rejected rather than reinterpreted.
- Advanced world lines require a matched Lua/DLL capability set.
- The checked-in DLLs predate the current Domestic source changes and must
  be rebuilt before release.
- Generalized V1 save, fixture, presentation and rollover compatibility
  are not established.
- Preservation of the Classic architecture is not proof of complete
  regression-free compatibility with every cup shape or newer release.

## Technical status summary

| Layer | Status |
|---|---|
| Domestic UI and drafts | Implemented, offline-tested |
| Classic compatibility | Architecture and recipe contracts preserved; complete regression compatibility not proven |
| Recipe and world schema | Implemented offline |
| Identity, allocation and staging | Implemented, offline-tested |
| Participant and bracket planning | Implemented, offline-tested |
| Groups planning | Implemented; native runtime pending |
| Rules and draw algorithms | Implemented, offline-tested |
| Calendar planner | Implemented; production commitments incomplete |
| Lua ABI and packet parsing | Implemented; live parser accepted V1 |
| Native generalized runtime | Source implemented; live blocked at B04 |
| PoC execution | Proven only for the hard-coded laboratory |
| Advanced Super Cups | Research complete; implementation pending |
| Release integration | Not complete; rebuilt matched binaries required |

See [HANDOFF.md](HANDOFF.md) for project status and
[FUNCTIONAL_CHANGES.md](FUNCTIONAL_CHANGES.md) for the user-facing
workflows. Detailed defect tracking is in [KNOWN_ISSUES.md](KNOWN_ISSUES.md).
