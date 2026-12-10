# Advanced Domestic Cups · Stage 1 consolidation and frozen V1 scope

**Status.** The Stage 1 Advanced knockout implementation is consolidated against the
operator-verified `d507f49` checkpoint. The V1 contract now uses complete divisions,
automatic home assignment and scheduling, fixed or annually redrawn random brackets,
and four-club group configuration with derived group counts. Case 1–3 Advanced knockout
runtime work is implemented offline. Groups + Knockout runtime remains Stage 2 and
Advanced Super Cups remain Stage 3. The isolated four-case laboratory builds successfully.
No FL27 process has been launched against this consolidated milestone, so none of it is
runtime-accepted.

## Reuse investigation

The branch contains PR #156 at commit `9ba3304b6df6f5e7be38db83981464b465bf4d3c`.
The local object database also contains PR #171 at
`e5d2bbaf4765b59334791b0887a38eba7c2dceb5` and PR #178 at
`87133d0eddaa53045db71fda9d83a852be042209`. Their authorship and attribution remain
with their original contributors; no upstream branch was merged.

PR #156 remains the primary registration and fixture-creation source:

- `kc_register` supplies the scoped `start_stage` and `register_all` sequence and the empty-list handoff.
- `kc_make_kind`, `CREATE_RVA` and `KC_SCHED_RVA` supply native fixture creation and calendar publication.
- `kc_season_of`, `kc_fresh`, `kc_winners` and `kc_new_edition` supply edition identity and stale-slot retirement.
- `kc_dates` supplies the per-kind/per-leg date-vector rewrite.
- The `kcup` Competition Info work supplies the reason the existing native bracket page can be reused once the regulation is visible in the correct category.

PR #171's `tcup` supplied proven patterns for edition-scoped ties, source-based
participants, yearly `ic_new_edition` reset, hosted Competition Info items and
round-by-round result recovery. Its `gdraw`, `tgroup`, `gstage`, `lphase` and
`lpname` hooks were reviewed for native draw and paginated presentation behavior.
V1 keeps the existing `domestic_knockout` and `dk_runner` rather than replacing them:
the proven draw-ordering and edition-identity mechanisms were adapted into the existing
stable competition/regulation contract. PR #178 only changes CONMEBOL package rules and
does not affect Domestic Cups runtime.

The existing `stcup` machinery supplies annual league membership, best-placed ordering
through `stc_league`, byes, preliminary rounds and delayed entry. The existing
`tcup`/continental machinery supplies independent competition records and native calendar
integration. Native records remain the source of truth for participants, fixtures,
results and winners.

## Architecture

Builder writes one versioned `domestic_cup data=` line for each Advanced cup. The packet contains:

- stable CID and regulation identity;
- display region and associated league regulation;
- European or calendar-year season mode;
- selected complete division regulations and optional staggered entry rounds;
- one date/fill/rule record per knockout round;
- the validated version 1–3 knockout graph;
- draw mode and seed (contract version 2).

Each cup owns a separate `domestic_runtime_cup` and `dk_runner`. Native records remain the source of truth for participants, match IDs, dates, scores and winners. Every cup has one regulation only. Classic cups, continental cups and unrelated regulations keep their existing paths.

Every edition refreshes the field from the complete current division memberships.
Promotion and relegation therefore update the field without changing competition
identity. `Fixed Bracket` preserves deterministic sporting order; `Random` applies a
stable permutation of the seed, edition and current club IDs within each entry band.
Reconstructing the same edition after save/load produces the same draw. The next edition
draws again. A new edition retires only the prior round slots and calendar links
belonging to that regulation, while every historical match record remains in native
history.

## Implemented behavior

- Standard 8-team knockout.
- 6-team bracket with byes.
- Nine-team brackets and other irregular complete-division fields with automatic byes.
- Irregular fields and preliminary rounds.
- Single-leg and two-legged rounds, including return dates and aggregate scoring.
- Staggered division entry.
- Multiple independent Advanced cups in one world.
- Joint Advanced-cup scheduling through the existing daily-capacity, commitment and
  three-day-rest search.
- Classic and Advanced cups in one world.
- Stable allocation and pinning of competition/regulation IDs.
- Annual edition cleanup and graph refresh.
- Champion retention through the existing save-backed cup-winner state.
- Native fixture creation, result recovery and no duplicate creation after reload.
- Competition Info category exposure under the entrants' domestic region.
- Fixed and random draws with reproducible edition identities.

### Frozen V1 configuration

- National Cup and League Cup: Standard Knockout, Staggered Knockout and the Groups +
  Knockout configuration. Every selected division enters in full.
- Knockout: single or two legs; extra time then penalties, or direct penalties;
  automatic byes and home assignment; fixed or random draw.
- Groups: exactly four clubs; group count is participant count divided by four;
  non-multiples of four are rejected; one or two round-robin cycles; one or two
  qualifiers; automatic knockout byes; points/GD/GF/stable-ID standings.
- Group draws: deterministic Random, Seeded four-pot allocation using existing
  division/table order, and Division Balanced. Manual pots are not exposed.
- Provisional capacities: 128 knockout, 128 staggered, 64 group entrants, four Super
  Cup entrants. The 64-club group target is enforced by planning; it is not yet a
  runtime capacity proof.

Top N selection, individual club selection/exclusions, geographic draws, arbitrary
restrictions, manual pots/byes/pairings, variable group size, best-placed qualifiers,
custom tiebreakers, away goals, third-place matches, replays, replacement chains,
multi-year frequencies and qualifiers + groups are rejected with actionable messages.
Existing experimental recipes are not silently reinterpreted. Manual domestic date
controls are removed; internal date allocation and scheduling contracts remain.

Groups + Knockout native runtime and Advanced Super Cup runtime remain out of scope.
Advanced cups attached to a dynamically generated Classic slot remain rejected because
that requires a separate ownership/handoff milestone.

## Verification

Focused Domestic discovery: 47 tests passed, six LuaJIT tests skipped because neither
available interpreter has Lupa. Qt/Cups checks: 55 passed. The Domestic workspace script:
114 checks passed. Translation JSON parses; `langcheck.py` reports the project-wide
remaining missing translations.

GCC compiled `fl26swiss.c` as a Windows DLL, SHA-256
`3912a34596985cee44469ceaf29a23feded06e7982778e8e385a04e8292fb15a`.
Zig 0.16.0 was invoked with workspace-local short cache directories. Every sub-compilation
still failed with `Unexpected` on cache writes, so the established Zig cross-build is not
claimed as a pass. Native harnesses were therefore run with the existing GCC fallback.

The following native harnesses passed:

- ownership declaration and conflict checks;
- stock-fixture door handoff;
- dedicated two-cup runtime contract parsing;
- deterministic random draw repetition for one edition and redraw in the next;
- native single- and two-leg fixture creation, aggregate recovery, interruption, isolation and rollover;
- both two-byte and four-byte native match-ID layouts.

Compilation and offline tests do not establish FL27 runtime behavior.

## Isolated laboratory

The consolidated laboratory is `out/domestic-runtime-lab-v1c/`. Earlier
`out/domestic-runtime-lab-10/` and the failed partial `v1`/`v1b` build artifacts are
preserved. The new laboratory was built from read-only FL27 archives and does not alter
the production installation or retained PoC profiles.

| Case | Coverage |
| --- | --- |
| `standard-eight` | One 8-team, seven-match Advanced cup |
| `nine-with-byes` | Nine entrants with seven opening byes |
| `irregular-and-two-leg` | Simultaneous nine-team fixed cup and nine-team random two-legged cup |
| `staggered-multiple-and-classic` | 17-team staggered random cup, second simultaneous Advanced cup, Classic cup, two divisions |

`manifest.json` records world paths, complete divisions, draw contracts, stable IDs,
participant counts, rounds, match counts, rule contracts and artifact hashes.
`fl26swiss.dll` and `fl26swiss.lua` in the laboratory root are the corresponding
native/loader artifacts. The case folders intentionally have no executable and were not
launched.

## Operator validation

Close FL27 and Sider before changing the isolated lab. Preserve the current `livecpk`, `modules/fl26swiss.lua` and `modules/fl26swiss.dll` in the isolated lab so the existing Classic and Advanced evidence remains recoverable.

Use one case and one fresh disposable career at a time:

1. Mount only the case's world folder under `SiderAddons/livecpk` and copy its `fl26world.txt` to `SiderAddons/modules`.
2. Install the laboratory's `fl26swiss.lua` and `fl26swiss.dll`, start the isolated lab, and verify the log reports matching ownership plus accepted cup contracts before creating the career.
3. Create a fresh career with a club from `Runtime League`. Use normal day advancement with Fast Forward off. Confirm the cup appears under the league's Competition Info category, with the expected participants, paginated native bracket and calendar dates.
4. Save before the opening round. Simulate the opening round, inspect winners and the next round, save again, exit both processes, and reload each checkpoint. Confirm stable match IDs, one calendar entry per match and no duplicate fixtures.
5. Complete the final and confirm the champion is present before rollover. Preserve a separate completed save, advance to the next season, and confirm prior matches remain while only the prior round slots/calendar links are retired.
6. Repeat once with `nine-with-byes`, once with `irregular-and-two-leg`, and once with
   `staggered-multiple-and-classic`. In the last case, also verify the Classic cup and an
   unrelated league remain unchanged. Reload before the opening round of the random draw,
   then verify the same pairings and match IDs are recovered rather than redrawn.

Stop at the first partial write, duplicate match, wrong participant, stale calendar link, missing History record or unrelated competition mutation. Close without saving and preserve the Sider log and save/journal pair.

## Known risks

- No live registration, native-maker, category-vector, bracket-page, result or rollover behavior has been verified for this production contract.
- Random draw determinism is covered offline for save/load reconstruction and annual
  redraw, but not yet against a live native save.
- Native Competition Info still uses the generic domestic category vector. PR #171's
  hosted `lphase`/`lpname` pager was investigated but not adapted; completed historical
  bracket pagination remains to be proven.
- Group runtime, group standings, qualifier handoff and group-draw UI presentation are
  planning contracts only until Stage 2.
- The GCC DLL is an offline artifact; the normal Zig build and FL27 executable compatibility still need confirmation on the operator environment.
- Existing stock match records on an old original cup are not proven distinguishable from this runtime's records; use a fresh career during validation.

## Checkpoint and next action

The primary branch starts at operator checkpoint `d507f49`; the independent Stage 1
checkpoint remains `31d769d`. The primary Git index is still read-only. The consolidated
V1 files are committed in `out/checkpoints/domestic-cups-stage1.git` on tag
`v1-consolidation`. The exact source file list is recorded in
[domestic-v1-checkpoint.md](domestic-v1-checkpoint.md).

The exact next operator action is to close FL27/Sider, install
`out/domestic-runtime-lab-v1c/fl26swiss.dll` and `fl26swiss.lua` into an isolated lab,
mount only `standard-eight`, and create one fresh `Runtime League` career. Capture the
opening Competition Info, registration trace, native fixture/calendar readback and
pre-round save. Do not begin with the random, multi-cup or staggered case.
