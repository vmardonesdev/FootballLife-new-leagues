# Domestic Cups Overhaul: Functional and UI Changes

**Status:** Engineering handoff document  
**Functional baseline:** `390c54c`  
**Current source:** `c6fdefb`  
**Audit date:** 2026-12-10

## Purpose and evidence conventions

This document describes the complete functional and user-facing redesign
of Domestic Cups relative to the verified PR #177 baseline at
`390c54c`. It is not a commit summary. Each significant change explains
the previous behavior, the current workflow, compatibility effects and
the limits of the available evidence.

The following labels are used:

- **Confirmed design decision:** explicitly established by the approved
  scope, repository documentation or implemented contract.
- **Inferred rationale:** a reasonable explanation of the design, but
  not recorded as an explicit project decision.
- **Implemented, offline-tested:** source and tests or generated
  artifacts exist; FL27 production behavior is not established.
- **PoC runtime:** verified only in the hard-coded isolated laboratory.
- **Consolidated V1 runtime:** the generalized implementation. This is
  currently blocked at B04.
- **Planning only:** configuration can be planned, but production Build
  or runtime rejects it.

Advanced V1 must not be described as runtime-validated.

This document separates four related concepts:

- **Original planned features:** the National Cup, League Cup, Super Cup
  and qualification capabilities approved for investigation.
- **Current implementation scope:** the smaller contract frozen during
  Stage 1.
- **Implementation status:** whether a capability is designed, coded,
  dormant, planning-only or implemented.
- **Runtime validation status:** whether evidence comes from offline
  tests, the hard-coded PoC or generalized V1.

The Stage 1 scope reductions record development order and current Build
restrictions. They are not definitive product-scope decisions. Mato is
free to determine the final scope.

## Before/after overview

| Area | Baseline `390c54c` | Current redesign |
|---|---|---|
| Main cup navigation | `Game Countries` and `Our Countries` tables | Dedicated `Domestic` workspace with tree, editor and overview |
| Cup activation | Checkboxes in dense league rows | Explicit `Add Cup` and `Remove Cups` workflows |
| Cup discovery | Scan large tables | Search by competition or country; grouped by continent and country |
| Cup metadata | Table labels and logos | Selector tags, flags, crests, headings and type metadata |
| Advanced configuration | No Domestic Advanced editor | Basics, Participants, Rounds & Rules and Calendar tabs |
| Participant selection | Legacy recipe controls | Complete divisions with optional staggered entry |
| Rules | Classic cup-generated behavior | Per-round Advanced rules with automatic home assignment |
| Draw | Legacy country-cup behavior | V1 Fixed or Random Advanced draw |
| Scheduling | Legacy date controls and copied calendars | Automatic Advanced date planning with a presentation-only Calendar tab |
| Removal | Untick or edit individual cup rows | Reviewed individual/bulk removal with dependencies |
| Qualification cleanup | Manual league/qualification editing | Automatic reassignment proposal with validation |
| League Editor | Cup controls embedded directly in league editing | Relationship overview plus targeted navigation to Domestic |
| Plan state | No unified Advanced status | Automatic checking, plan diagnostics and reviewed Apply |

## Explicit creation instead of checkbox activation

### Previous behavior

The baseline Cup page displayed every eligible game or custom league in a
table. A user activated a cup by ticking a checkbox, then edited its name
or logo in adjacent cells.

This made the existence, type and dependencies of a cup implicit in a
large table:

- Unavailable competitions still occupied rows.
- National, League and Super Cup roles had to be understood from column
  position.
- Advanced ownership could not be represented clearly.
- Removing a cup looked like an ordinary checkbox edit even when it had
  qualification or Super Cup dependencies.

### Current behavior

The main workflow is now:

1. Open `Cups > Domestic`.
2. Select an existing cup or choose `Add Cup`.
3. Choose country and cup type.
4. Choose Classic or Advanced where both routes are available.
5. Choose the associated division.
6. Enter a name and optional logo.
7. Configure the cup through the dedicated editor.

Only enabled competitions appear as selectable leaves in the Domestic
tree.

### Rationale

**Confirmed:** the approved UI redesign called for a dedicated Domestic
workspace and a user-approved Slice 11B–11H.1 creation flow.

**Inferred:** explicit creation reduces accidental activation, makes cup
role and ownership visible, and creates a natural point for eligibility
and dependency validation.

### Implementation and status

- `DomesticEditor.creation_catalog()` builds eligible creation routes.
- `DomesticEditor.occupied_cup_roles()` prevents duplicate National and
  Super Cup roles.
- `AddCupDialog` collects country, type, mode, host, name and artwork.
- `create_competition()` creates an `advanced_domestic_cups` entry.
- `create_legacy()` creates a Classic cup by updating the established
  hidden legacy fields.

Relevant commits: `5692e52`, `28dcb0e`, `27fa203`, `6984ec1`,
`42b2739`.

Relevant source:

- [`tools/modstudio/pages/domestic.py`](../../tools/modstudio/pages/domestic.py)
- [`tools/modstudio/pages/domestic_widgets.py`](../../tools/modstudio/pages/domestic_widgets.py)

Status: **implemented and offline-tested**.

## Preservation of Classic bookkeeping

The explicit UI does not replace the Classic recipe contract.

### Previous behavior

Classic National, League and Super Cup state lived in:

- `game_cups` for game leagues.
- `leagues[].cup`, `supercup` and `league_cup`.
- Names, logos, dates and lower-division participation fields in the
  same league recipe.
- Existing `cup_ids` and ID-ledger pins.

### Current behavior

The hidden `GameCupsEditor` and `OurCupsEditor` remain responsible for
Classic table state and conflict detection.

When a user creates a Classic cup through `Add Cup`:

- The underlying Classic field is updated.
- Existing recipe names and logos are preserved.
- Existing qualification and ID references remain intact.
- The visible Domestic selector rebuilds from those fields.

Creating an Advanced cup does not silently migrate an existing Classic
cup. Except for a supported in-place original National Cup, the two paths
remain separately identified.

### Compatibility effect

Recipes without `advanced_domestic_cups` continue to use their Classic
fields. Existing Classic fields remain the source of truth for Classic
Build behavior.

Status: **implemented and offline-tested; Classic Build paths remain
the pre-existing established paths**.

## Dedicated Domestic workspace

### Previous behavior

Cup editing was split between `Game Countries` and `Our Countries`.
Users had to switch tabs depending on whether the league belonged to the
game or the custom world.

### Current behavior

`Cups > Domestic` provides:

- A selector on the left.
- The selected competition editor in the center.
- A persistent competition overview and diagram on the right.

The workspace supports:

- Per-world draft retention.
- Switching projects without losing dirty drafts.
- Reconciliation when external league or artwork changes occur.
- Deferred construction of legacy editors to reduce initial load.
- Automatic retirement of background checks when the page closes.

### Rationale

**Confirmed:** the redesign was approved to replace duplicate cup
management controls and create a shared Domestic management surface.

**Inferred:** a single workspace makes National, League and Super Cup
relationships easier to understand and gives Advanced plans a stable
editing context.

Relevant commits: `5692e52`, `28dcb0e`, `a73c1a8`, `97d52e2`,
`5df6ce1`.

Status: **implemented and offline-tested**.

## Competition selector, search, flags, crests and tags

### Selector structure

Competitions are grouped:

```text
Continent
  Country
    Competition
```

Each leaf shows:

- Competition name.
- `NC`, `LC` or `SC` type label.
- `game` or `ours` origin.
- Competition crest when available.

Country nodes show cached national flags.

### Search

Search can match:

- Competition name.
- Competition code.
- Country name.
- Country aliases used by the existing picker infrastructure.

### Artwork

Artwork resolution uses one shared order:

1. Explicit imported competition/logo path.
2. Asynchronous file copy from the editable world.
3. Shared game-art cache by CID.
4. No icon.

The selected competition heading, tree leaf, Associated Division picker,
League Editor relationship panel and removal dialog reuse the same
artwork sources rather than launching independent decoders.

Game data reloads invalidate the relevant artwork cache.

### Design rationale

**Confirmed:** sharing imported artwork and picker navigation was
approved as part of the UI polish.

**Inferred:** showing role and ownership directly prevents users from
confusing a stock cup, generated Classic cup and standalone Advanced cup.

Relevant commits: `28dcb0e`, `a73c1a8`, `42b2739`, plus predecessor
PR #177 artwork work.

Status: **implemented and offline-tested**.

## Add Cup workflow

### Eligibility

The dialog only offers valid combinations:

- Countries with an eligible division.
- National Cup only when the country does not already occupy the role.
- League Cup hosts with an available Classic or Advanced route.
- Super Cup only where the Classic dependency is satisfiable.

### Advanced route

Advanced National and League Cup requests initially consist of:

- `kind`
- `code`
- `name`
- optional `logo`
- `format: knockout`
- selected divisions

The Builder later adds stable IDs, region, season mode, participant
total and graph.

### Classic route

The Classic route selects the existing league slot and writes the
established Classic name/logo fields. It does not create an
`advanced_domestic_cups` object.

### Super Cup route

Super Cups remain Classic. They are offered only through the existing
Classic dependency model.

### Current limitation

The explicit dialog handles eligibility, but production Advanced
availability remains blocked by the unresolved V1 runtime. Planning and
Apply are not equivalent to runtime acceptance.

Relevant source: [`AddCupDialog`](../../tools/modstudio/pages/domestic_widgets.py).

Status: **implemented and offline-tested**.

## National Cups, League Cups and Super Cups

| Competition | Classic behavior | Advanced behavior | Current status |
|---|---|---|---|
| National Cup | Generated from eligible top/lower divisions or existing stock cup | Customize supported original National Cup in place, or generate an `FL_ADV_*` cup if the country has no National Cup role | UI and planning implemented; V1 runtime blocked |
| League Cup | Existing single-match bracket of the division and one below, up to 44 clubs | Standalone generated Advanced knockout; generated Classic-slot anchors are planning-only | UI and planning implemented; V1 runtime blocked |
| Super Cup | Existing two-club final: league champion versus National Cup winner | Planned advanced formats and sources are not yet implemented | Classic path preserved; advanced research complete, implementation pending |

### National Cup specifics

- A National Cup is a country-level role.
- Existing original National Cups can retain their CID, regulation,
  code and qualification references in Advanced mode.
- Generated National Cups use a unique `FL_ADV_*` code.
- National Cup selection cannot silently duplicate an existing stock,
  legacy or pending Advanced National Cup.

### League Cup specifics

- Multiple League Cups can be associated with different divisions.
- A generated Advanced League Cup does not require a Classic competition.
- A saved generated League Cup can be planned as an Advanced anchored
  cup, but Build currently rejects the ownership handoff.
- League Cup Winner qualification is not added by this V1 implementation.

### Super Cup specifics

- The Super Cup depends on the National Cup.
- Selecting the National Cup for removal automatically includes an
  enabled dependent Super Cup.
- The removal path blocks when that dependency cannot be resolved.
- Advanced single-match, two-legged and Final Four designs were
  researched but are not implemented.
- Advanced source selection, duplicate replacement rules and venue
  configuration remain planned work.

## Classic versus Advanced modes

| Mode | Registration | Editing model | Runtime |
|---|---|---|---|
| Classic | Existing recipe/native registrations | Existing cup tables, dates and league links | Existing Classic path |
| Advanced | Separate `advanced_domestic_cups` planning contract | Dedicated four-tab editor | Generalized V1 source exists but is not runtime-validated |

The mode selector is enabled only when a route exists.

Facts shown in the editor include:

- Competition code.
- Competition ID.
- Regulation ID.
- Original versus generated ownership.
- Classic anchor when applicable.

The UI labels Advanced functionality separately from “runtime accepted.”

## Conversion between Classic and Advanced

### Supported transitions

| Starting slot | Classic → Advanced | Advanced → Classic |
|---|---|---|
| Supported original National Cup | In-place original identity retained | Advanced request removed; stock Classic cup remains |
| Generated Classic National or League Cup | Planning anchor retained | Advanced request removed; Classic slot remains |
| Standalone generated Advanced cup | Not applicable | No Classic registration to restore |
| Super Cup | Not available | Not applicable |

### User workflow

The user changes `Mode` from `Classic` to `Advanced` or back. A
confirmation dialog explains:

- What identity and references are retained.
- What Advanced configuration will be created.
- What configuration restoring Classic will discard.

The visual selector remains on the actual current mode until the user
confirms.

### Compatibility implications

- Original in-place conversion is intended to preserve qualification
  links.
- Generated Classic-slot conversion is explicitly blocked at production
  Build because its ledger/runtime ownership handoff is not implemented.
- Switching back to Classic discards the Advanced request; it does not
  preserve a hidden copy of the Advanced plan.
- Standalone Advanced cups cannot be “restored” to Classic.

Relevant commits: `97d52e2`, `a672e65`, `d507f49`, `d3fa44d`.

Status: **original in-place conversion is implemented in the supported
planning contract; runtime remains unvalidated. Generated-slot
conversion is planning only.**

## Original versus generated competition ownership

### Original ownership

Supported Advanced original National Cups:

- Retain the original competition and regulation IDs.
- Retain the competition code and name.
- Zero the stock participant count.
- Remove stock entry rows from the staged candidate tables.
- Declare `suppress_stock: true`.

This keeps qualification and imported-competition identity stable.

### Generated ownership

Generated cups:

- Receive a new `FL_ADV_*` competition code.
- Receive a fresh CID/regulation pair.
- Use an empty competition/regulation prototype.
- Declare `suppress_stock: false`.
- Are pinned through the shared ID ledger on later Builds.

### Compatibility implications

- Removing or renaming source leagues updates Advanced division and
  Classic-anchor references.
- Switching source worlds requires a fresh process because the native
  ownership declaration is process-bound.
- An Advanced world must be mounted with matching loader and DLL
  artifacts.

Status: **implemented and offline-tested**.

## Participant selection

### Full-division participation

V1 selects every current club in each selected division.

The model:

- Requires complete current membership.
- Rejects duplicate clubs across divisions.
- Requires all selected divisions to share the cup’s domestic region.
- Calculates participant count from the selected rosters.
- Refreshes membership annually after promotion and relegation.

### Top N, Best Placed Teams and individual selection

Top N and Best Placed Teams were part of the original planned participant
model. The Stage 1 contract currently selects complete divisions:

- `top` is rejected by the current Advanced Builder.
- Best Placed Teams remains in dormant participant-resolution code but
  is not accepted by the current UI/Build contract.
- No final product decision has been made about restoring these selectors.

Individual club inclusion, exclusion or random selection was not
established as part of the initial planned scope. Its absence from the
current UI therefore differs from Top N: it is not a known planned
feature awaiting implementation.

### Rationale

**Confirmed:** the Stage 1 freeze explicitly selected complete divisions.

**Inferred:** complete divisions give deterministic annual membership,
avoid dependence on previous-season standings for a minimum viable
runtime, and align cup refresh with promotion and relegation.

### User workflow

In `Participants`, users:

1. See all eligible divisions with crests and club counts.
2. Tick the divisions that participate.
3. See the calculated total and capacity status.
4. In Staggered mode, choose the entry round for each selected division.

Status: **implemented and offline-tested. Native annual membership
refresh has not passed consolidated V1 live validation.**

## Staggered division entry

### Previous behavior

Classic generated cups followed their established field expansion and
host/lower-division patterns. There was no general per-division entry
round editor.

### Current behavior

`Staggered Knockout` allows each complete division to enter at a chosen
round.

The graph planner:

- Carries earlier winners forward.
- Adds each later division as a cohort.
- Places automatic byes.
- Ensures the bracket completes within eight logical rounds and fourteen
  native kinds.

### Current limitation

Staggered entry is offline-tested but has no consolidated V1 live run.
The hard-coded PoC used one initial field and three fixed rounds.

Relevant commits: `c0e1ada`, `0496cbf`, `d507f49`.

Status: **implemented and offline-tested; not runtime-validated**.

## Knockout formats and automatic byes

### Supported formats

- Flexible Knockout: all selected clubs enter together.
- Staggered Knockout: division cohorts enter in specified rounds.
- Groups + Knockout: planned feature with UI and planning implemented;
  native runtime pending.

V1 supports irregular totals rather than only 2, 4, 8, 16 or 32 clubs.

Examples from tests include:

- 6 clubs: two opening byes.
- 9 clubs: seven opening byes.
- 13 clubs: three opening byes.
- 64, 92, 116 and 128 clubs.

### User presentation

The Rounds tab shows:

- Entrants.
- Tie count.
- Match count.
- Bye count.
- Per-round controls.

The overview diagram summarizes the path to the final.

### Limitation

Offline bracket generation and native harnesses do not prove fixture
creation or presentation in consolidated V1.

Status: **implemented and offline-tested; runtime blocked**.

## Single-leg and two-legged rounds

### Behavior

Each round can be:

- Single leg, with the first named side hosting.
- Two legs, with the first side hosting leg one and the second side
  hosting the return.

Aggregate scoring and a decisive tie-break are part of the native runner
contract.

### Current source defect

The current native initializer assigns return-day records only when the
first round has a return leg. A configuration with a single-leg first
round and a later two-legged round can therefore lose the later return
dates.

This is a confirmed source finding, not an intentional limitation. It
should be resolved before two-leg support is described as generally
usable.

Status: **offline planner/harness support exists; mixed-leg native
association is incomplete and not runtime-validated**.

## Round rules

### Available controls

Each round supports:

- One or two legs.
- Extra time then penalties.
- Direct penalties.

Automatic home order is enforced.

Unsupported saved rules, such as “extra time only” or “no tie-break,”
remain visible as unsupported rather than being silently rewritten.

### Bulk controls

`Apply to All Rounds` copies the selected default rule to every generated
round in one draft revision.

### Planned or explored rules beyond the current controls

Neutral venues, custom venue order and broader tie-rule configuration
were part of the original planned match behavior. They are not exposed by
the current Stage 1 Build contract.

Away-goals variants, third-place matches, replays and custom tiebreakers
were explored in later design work but were not established as part of
the original planned feature list. They are not active controls in the
current implementation.

Status: **implemented and offline-tested; native mixed-rule behavior is
not runtime-validated**.

## Fixed and Random draws

### Fixed Bracket

- Preserves current division and membership order.
- Produces a stable bracket from edition to edition.
- Is intended to reconstruct the same graph after save/load.

### Random

- Applies a deterministic permutation within each entry band.
- Uses seed, edition and club identity.
- Is intended to reproduce the same edition after reload.
- Is intended to draw again in the next edition.

### User workflow

The Basics tab exposes:

- `Fixed Bracket`
- `Random`
- Draw number for Random

The UI seed range is narrower than the underlying unsigned 32-bit recipe
contract. This does not invalidate manually imported larger seeds, but it
limits GUI entry.

### Evidence

- Builder-side Python planning uses SHA-256 ranking over `seed:club`; it
  does not include edition and is not the same algorithm as the native
  mixer.
- At runtime, `dr_refresh_clubs()` applies the native mixer over seed,
  edition and the current native club values for every initialized
  edition, including the first. This native refresh is the authoritative
  execution path for participant order.
- The Python result is used for Build planning and graph-packet
  construction. No source evidence establishes that Python and native
  random draws produce the same order.
- Python tests cover deterministic planning for fixed inputs.
- Native harnesses cover same-edition replay and next-edition redraw.
- The live PoC used a fixed graph.
- Consolidated V1 Random has not been live-tested.

Status: **both draw paths are implemented separately and offline-tested;
their outputs are not established as equivalent, and generalized V1
Random/save-reload behavior remains runtime-unvalidated**.

### Broader planned draw scope

Seeded and regional draws were part of the original planned draw and
seeding work. Current compatibility code can identify some older draw
contracts, but the active Stage 1 Advanced Build accepts only Fixed and
Random. This is a current contract restriction, not a final decision to
omit seeded or regional draws from the product.

## Groups + Knockout: planned feature

Groups + Knockout remains a planned feature. The UI and planning
contracts are implemented, while native runtime work is pending.

### Planning contract

- Exactly four clubs per group.
- Group count derived from participant count.
- 4–64 total participants.
- Participant count divisible by four.
- One or two round-robin cycles.
- One or two qualifiers per group.
- At least two knockout qualifiers.
- Automatic knockout byes.

### Group draws

- Random: deterministic seeded whole-field allocation.
- Seeded: four pots based on existing division/table order.
- Division Balanced: spreads complete divisions across groups.

Manual pots and variable group sizes are not exposed.

### Runtime status

The production Build gate explicitly rejects Groups + Knockout.

`fl26domestic_groups.h` contains offline group parsing, standings and
qualifier handoff logic, but there is no production caller. Group
fixtures are therefore not currently usable in production V1.

Relevant commits: `789b267`, `cb2682e`, `d507f49`, `d3fa44d`.

Status: **UI and planning implemented; native runtime pending; not
available for production Build at this checkpoint.**

## Automatic calendar allocation

### Previous behavior

Classic cups used:

- Copied native cup calendars.
- Explicit dates or date overrides from the League Editor.
- Existing league-cup date controls.

### Current Advanced behavior

- Automatic dates are generated for each round and leg.
- European and calendar-year season modes are distinguished.
- Cups planned together are allocated jointly.
- Three-day rest, dependencies and daily capacity are represented in
  the planner.
- The Calendar tab presents estimated automatic dates.
- New manual Advanced round/group dates are rejected by the current
  Stage 1 contract.

### Important current limitation

Production `world_lines()` is called without league or continental
commitments. The scheduler supports commitments and tests use them, but
the current Build path supplies an empty commitment set.

The resulting dates are therefore not yet proven to avoid all real
league, continental and domestic fixtures as the UI text implies.

Classic National/Super Cup overrides and League Cup dates continue to use
their existing League Editor controls.

Status: **automatic planning implemented and offline-tested;
production commitment integration is incomplete; V1 dates are not
live-accepted**.

## Remove Cups and bulk removal

### Previous behavior

Users could untick cup checkboxes or edit individual fields. Dependency
handling was scattered across cup, Super Cup, league and qualification
editing.

### Current behavior

`Remove Cups` opens a two-step workflow:

1. Searchable picker grouped by continent and country.
2. Review of cups and related effects.

The review includes:

- Selected cups.
- Dependent Super Cups.
- Qualification places to be moved.
- Lower-division cup entries to be cleared.
- Blocking conflicts.

The confirmation button is enabled only after a reviewable plan exists.
If dependencies change after review, the dialog refreshes and asks for
another review.

### Bulk behavior

Multiple cups can be selected together. Apply/Undo treats all affected
cup and qualification changes as one transaction.

### Classic bookkeeping

For Classic cups, removal still ultimately clears the underlying recipe
checkbox. Advanced cups remove their `advanced_domestic_cups` request.

Status: **implemented and offline-tested**.

## Dependency review and confirmation dialogs

| Dialog/workflow | Purpose |
|---|---|
| `Add Cup` | Country, role, mode, division, name and logo |
| Format switch | Confirm Classic/Advanced conversion and explain retained or discarded data |
| Remove Cups picker | Search and select removable competitions |
| Removal review | Show dependencies, qualification moves and blockers |
| League relationship panel | Explain cup relationships and open the exact Domestic cup |
| Automatic plan validation | Show pending/checking/valid/invalid Advanced state |

Removal cannot proceed when:

- A dependent Super Cup cannot be safely removed.
- The Intercontinental replacement still references the cup.
- A cinematic reference remains.
- A legacy qualification source has no unambiguous eligible position.
- Lower-division participation is ambiguous.
- There are insufficient open league positions for Cup Winner places.
- Another editor changed the same cup after review.

Status: **implemented and offline-tested**.

## Continental qualification reassignment

When a removable generated National Cup is referenced as a cup-winner
qualification source:

- The current destination is retained.
- The current qualification stage is retained.
- The Cup Winner place is replaced by the first eligible unused league
  position in the same source.
- Destinations are assigned in deterministic source order.
- Matching preliminary-round markers are updated.
- Structured CONCACAF v3 stage entries are patched in place.
- The proposed qualification tables are validated before mutation.

The operation blocks rather than guessing when:

- No open position remains.
- Legacy CONCACAF access cannot identify an eligible league position.
- Old and new representations conflict.
- A preliminary marker cannot be matched.
- Required source tables cannot be verified.

This changes the qualification source from “cup winner” to a league
position; it does not silently leave a broken cup reference.

Status: **implemented and offline-tested. No live career validation of a
reassigned place was found.**

## League Editor relationships and navigation

### Previous behavior

Cup controls were duplicated across the League Editor and Cups page.
Understanding which competition belonged to a league required navigating
between pages manually.

### Current behavior

The League Editor’s `Domestic cups` section shows:

- Competition name.
- Type tag.
- Original or custom origin.
- Classic or Advanced mode.
- Participation relationship.
- Associated crest.

Each row can open the exact competition in `Cups > Domestic`.

Saved leagues retain league-specific settings:

- Lower-division cup participation.
- League-specific date controls.
- Third cup settings.
- Cup finals presentation and cinematics.

If the League Editor has unsaved changes, navigation asks the user to
save or discard them first.

Builder validation prevents bypassing removal dependencies by unticking a
cup in the League Editor.

Relevant commits: `5df6ce1`, `a672e65`.

Status: **implemented and offline-tested**.

## Validation states and Apply behavior

### Automatic checking

The Advanced editor schedules a plan check 500 ms after a change.

Visible states:

- Plan pending.
- Checking plan.
- Valid offline plan.
- Invalid plan.

The editor displays:

- Participant total.
- Fixture and matchday estimates.
- Round diagram.
- Calendar estimates.
- Diagnostics.

### Apply behavior

- Apply is disabled until the editor has a dirty draft.
- Stale worker results are discarded.
- External changes cause conflict handling rather than blind overwrite.
- Removal review is revalidated before mutation.
- Builder drafts from Domestic, Continental and International can be
  applied together in one Undo step when the combined Build workflow
  validates them.

### Current UI defect

The Advanced overview currently says:

```text
Live compatibility pending · Build disabled
```

The production gate nevertheless permits ordinary knockout V1 requests.
No separate Build prevention tied to this label was found.

This is a confirmed UI/status inconsistency introduced before the final
runtime implementation. It should not be interpreted as evidence that
runtime is accepted or that Build is guaranteed to produce a usable
world.

## Backward compatibility

### Recipes without Advanced Cups

- No `advanced_domestic_cups` key means the existing Classic path is
  unchanged.
- Existing Classic cup recipes require no migration.
- Existing IDs remain governed by existing pins and ledgers.

### Pre-freeze Advanced recipes

Experimental fields such as Top N, manual dates, removed draw methods and
variable group definitions are rejected with explicit diagnostics.
They are not reinterpreted silently. These restrictions describe the
current Stage 1 contract and do not establish final product scope.

### World-file compatibility

Advanced worlds add:

```text
domestic_owner 1 ...
domestic_cup data=...
```

Older modules generally skip unknown line kinds, but that does not make an
Advanced world safe for older loaders. Original competition/table changes
and stock suppression require the matching Lua and DLL capability set.

### Current compatibility gaps

- `has_edits()` does not count `advanced_domestic_cups`. A cup-only
  recipe with no custom leagues can be rejected by `load_recipe()` as
  “the recipe adds no league and changes nothing.”
- Canonical recipe and world-file reference pages do not yet document the
  Advanced keys and lines.
- The current source and tracked native binaries are not matched.
- Advanced V1 live behavior is incomplete.

Status: **the Classic architecture and recipe contracts are preserved by
design. Complete regression-free Classic compatibility has not been
proven across every cup shape or future upstream release. Advanced
backward compatibility is fail-closed but not complete.**

## Planned features not delivered by the current implementation

### Planned features with implementation or runtime still pending

| Capability | Current status |
|---|---|
| Groups + Knockout native runtime | UI and planning implemented; runtime pending |
| Advanced Super Cup formats | Research complete; implementation pending |
| Seeded and regional draws | Original planned scope; not active in Stage 1 |
| Best Placed Teams and Top N | Original planned scope; dormant resolver only |
| Neutral and custom venue behavior | Original planned scope; not active in Stage 1 |
| Generated Classic-slot ownership handoff | Planning available; current Build restriction |
| Full historical bracket pagination | Presentation work incomplete |
| Consolidated V1 live acceptance | Blocked at B04 |

### Current Stage 1 contract restrictions

The current implementation also rejects or omits the following options.
This table records the historical Stage 1 contract; it is not a release
decision for Mato.

| Restriction | Context |
|---|---|
| Manual Advanced dates | Removed during Stage 1 consolidation |
| Manual pots, byes or pairings | Not active in Stage 1 |
| Variable group size | Stage 1 fixes groups at four clubs |
| Qualification after additional groups | Outside the initial project plan |
| Individual club selection or exclusion | Not established as original planned scope |
| Third-place matches and replays | Explored, not active |
| Replacement chains | Not active in Stage 1 |
| Multi-year frequencies | Not active in Stage 1 |

Some restrictions correspond to original planned features; others are
additional constraints that emerged during the Stage 1 design. They
should not be presented as final decisions about maximum feature
coverage.

## Implementation and validation map

| Functional area | Main commits | Primary source | Evidence status |
|---|---|---|---|
| Domestic workspace | `5692e52`, `28dcb0e`, `a73c1a8` | `pages/domestic.py`, `pages/domestic_widgets.py` | Offline UI tests |
| Explicit creation/eligibility | `27fa203`, `6984ec1` | `AddCupDialog`, `creation_catalog` | Offline UI tests |
| Classic/Advanced conversion | `97d52e2`, `a672e65`, `d507f49` | `change_mode`, `customize`, `FormatSwitchDialog` | Offline UI tests; runtime blocked |
| Participant planning | `2c68859`, `c0e1ada` | `domestic_participants.py`, `domestic_knockout.py` | Offline planner tests |
| Knockout graph | `f464927`, `0496cbf` | `domestic_knockout.py`, `fl26domestic_knockout.h` | Offline native harnesses |
| Fixture recovery | `0957336` | `fl26domestic_runner.h` | Offline native harnesses |
| Round rules | `cb2682e`, `d3fa44d` | `domestic_rules.py` | Offline tests |
| Fixed/random draws | `d3fa44d` | `domestic_rules.py`, `fl26domestic_draw.h` | Offline tests |
| Groups planning | `789b267`, `cb2682e` | `domestic_groups.py`, `fl26domestic_groups.h` | Planning/offline only |
| Automatic calendar | `cb2682e`, `d507f49` | `domestic_calendar.py`, `domestic_runtime.py` | Offline; missing production commitments |
| Cup creation/removal | `5df6ce1`, `a672e65` | `domestic.py`, removal modules | Offline UI/management tests |
| Qualification reassignment | `5df6ce1`, `a672e65` | `cup_removal.py` | Offline tests |
| League relationships | `5df6ce1`, `a672e65` | `domestic_links.py`, `builder.py` | Offline Qt tests |
| Advanced ownership/staging | `85aa7f3`, `7c6eda6`, `da8100b` | `leaguebuilder.py`, `fl26world.py` | Offline identity/staging tests |
| Native registration/runtime | `d507f49`, `ff7d1d5`, `c6fdefb` | `fl26domestic_runtime.h`, `fl26swiss.c` | V1 blocked at B04 |
| Classic PoC control | `599f409`, `e43c111` | PoC laboratory | Live through quarter-finals |
| Advanced PoC | `12bf4bd`–`9af6658` | PoC headers/lab | Live through 2027 quarter-finals and semi-final allocation |

Recorded test counts in the existing V1 documentation do not exactly
match the current static inventory. No current complete test log was
found for `c6fdefb`, and this documentation phase did not rerun
stateful test suites.

## Handoff conclusion

The redesign substantially improves cup discovery, creation, editing,
removal and relationship management. It also establishes a coherent V1
planning and native architecture for Advanced cups.

The functional and evidence boundaries must remain explicit:

- Classic cups continue through the established production path.
- The Advanced PoC proves the feasibility of core native operations.
- Consolidated Advanced V1 is implemented in source and tested offline,
  but B04 blocks live registration.
- Groups + Knockout is a planned feature with UI and planning implemented
  and native runtime pending.
- Advanced Super Cups are planned; research is complete and implementation
  is pending.

No functional claim in this document should be used to override that
runtime status.
