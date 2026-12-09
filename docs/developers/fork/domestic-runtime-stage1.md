# Advanced Domestic Cups · Stage 1 runtime engine

**Status.** Builder integration, the per-cup runtime contract, native multi-cup registry, date-vector routing, native fixture adapter, annual graph refresh, rollover cleanup and Competition Info category exposure are implemented. The four-world isolated validation laboratory builds successfully. No FL27 process has been launched against these changes, so runtime behavior remains unverified.

## Reuse investigation

The branch contains PR #156 at commit `9ba3304b6df6f5e7be38db83981464b465bf4d3c`. Its code is the primary reusable source:

- `kc_register` supplies the scoped `start_stage` and `register_all` sequence and the empty-list handoff.
- `kc_make_kind`, `CREATE_RVA` and `KC_SCHED_RVA` supply native fixture creation and calendar publication.
- `kc_season_of`, `kc_fresh`, `kc_winners` and `kc_new_edition` supply edition identity and stale-slot retirement.
- `kc_dates` supplies the per-kind/per-leg date-vector rewrite.
- The `kcup` Competition Info work supplies the reason the existing native bracket page can be reused once the regulation is visible in the correct category.

The existing `stcup` machinery supplies annual league membership, best-placed ordering through `stc_league`, byes, preliminary rounds and delayed entry. The existing `tcup`/continental machinery supplies independent competition records and native calendar integration. The new code reuses the existing `domestic_knockout`, `dk_runner`, native match records and `DOMESTIC_NATIVE_IO`; it does not create another bracket algorithm.

PRs #161, #171, #172 and #178 could not be read from GitHub because this environment cannot resolve `github.com`. Their commits are not present in the local object database. No code or behavior from those drafts was merged or assumed. Existing branch notes that cite pinned upstream lines remain the only evidence for those unavailable drafts.

## Architecture

Builder writes one versioned `domestic_cup data=` line for each Advanced cup. The packet contains:

- stable CID and regulation identity;
- display region and associated league regulation;
- European or calendar-year season mode;
- selected division regulations, Top N counts and entry rounds;
- one date/fill/rule record per knockout round;
- the validated version 1–3 knockout graph.

Each cup owns a separate `domestic_runtime_cup` and `dk_runner`. Native records remain the source of truth for participants, match IDs, dates, scores and winners. Every cup has one regulation only. Classic cups, continental cups and unrelated regulations keep their existing paths.

The first edition uses Builder's configured draw order. Later editions keep the proven graph shape and refresh the club IDs from the current league membership in best-placed order. Promotion, relegation and Top N selection therefore update annually without changing the competition identity. A new edition retires only the prior round slots and calendar links belonging to that regulation, while every historical match record remains in native history.

## Implemented behavior

- Standard 8-team knockout.
- 6-team bracket with byes.
- Irregular fields and preliminary rounds.
- Single-leg and two-legged rounds, including return dates and aggregate scoring.
- Staggered division entry.
- Multiple independent Advanced cups in one world.
- Joint Advanced-cup scheduling through the existing daily-capacity and three-day-rest search.
- Classic and Advanced cups in one world.
- Stable allocation and pinning of competition/regulation IDs.
- Annual edition cleanup and graph refresh.
- Champion retention through the existing save-backed cup-winner state.
- Native fixture creation, result recovery and no duplicate creation after reload.
- Competition Info category exposure under the entrants' domestic region.
- Existing Advanced cup UI, rules, dates and seeded/shuffled/regional first-edition draw options.

Groups + Knockout and Advanced Super Cup remain out of scope. Advanced cups attached to a dynamically generated Classic slot remain rejected because that requires a separate ownership/handoff milestone.

## Verification

Focused Python suites: 51 tests passed across runtime contracts, flexible knockout planning, domestic calendar, participants, staged identity and Advanced cup identity. Existing suites that need PySide6 or Lupa are unavailable in the current interpreter; six LuaJIT tests skip without Lupa.

GCC compiled `fl26swiss.c` as a Windows DLL and syntax-checked it with the existing build flags. The DLL exports `fl26_swiss_domestic_cups`, `fl26_swiss_domestic_owners` and `fl26_swiss_install`; SHA-256 is recorded in the laboratory manifest context. The native ownership, door, runtime-contract and runner harnesses pass. Zig 0.16.0 starts from a workspace copy, but its cache writes fail in this sandbox, so the established Zig cross-build is not claimed as a pass.

The following native harnesses passed:

- ownership declaration and conflict checks;
- stock-fixture door handoff;
- dedicated two-cup runtime contract parsing;
- native single- and two-leg fixture creation, aggregate recovery, interruption, isolation and rollover;
- both two-byte and four-byte native match-ID layouts.

Compilation and offline tests do not establish FL27 runtime behavior.

## Isolated laboratory

The generated laboratory is `out/domestic-runtime-lab-10/`. It was built from read-only FL27 archives and does not alter the production installation or the retained PoC profiles.

| Case | Coverage |
| --- | --- |
| `standard-eight` | One 8-team, seven-match Advanced cup |
| `six-with-byes` | Six entrants with two opening byes |
| `irregular-and-two-leg` | Simultaneous 5-team irregular cup and 8-team two-legged cup |
| `staggered-multiple-and-classic` | 12-team staggered cup, second simultaneous Advanced cup, Classic cup, two divisions |

`manifest.json` records world paths, stable IDs, participant counts, rounds, match counts and rule contracts. `fl26swiss.dll` and `fl26swiss.lua` in the laboratory root are the corresponding native/loader artifacts. The case folders intentionally have no executable and were not launched.

## Operator validation

Close FL27 and Sider before changing the isolated lab. Preserve the current `livecpk`, `modules/fl26swiss.lua` and `modules/fl26swiss.dll` in the isolated lab so the existing Classic and Advanced evidence remains recoverable.

Use one case and one fresh disposable career at a time:

1. Mount only the case's world folder under `SiderAddons/livecpk` and copy its `fl26world.txt` to `SiderAddons/modules`.
2. Install the laboratory's `fl26swiss.lua` and `fl26swiss.dll`, start the isolated lab, and verify the log reports matching ownership plus accepted cup contracts before creating the career.
3. Create a fresh career with a club from `Runtime League`. Use normal day advancement with Fast Forward off. Confirm the cup appears under the league's Competition Info category, with the expected participants, paginated native bracket and calendar dates.
4. Save before the opening round. Simulate the opening round, inspect winners and the next round, save again, exit both processes, and reload each checkpoint. Confirm stable match IDs, one calendar entry per match and no duplicate fixtures.
5. Complete the final and confirm the champion is present before rollover. Preserve a separate completed save, advance to the next season, and confirm prior matches remain while only the prior round slots/calendar links are retired.
6. Repeat once with `six-with-byes`, once with `irregular-and-two-leg`, and once with `staggered-multiple-and-classic`. In the last case, also verify the Classic cup and an unrelated league remain unchanged.

Stop at the first partial write, duplicate match, wrong participant, stale calendar link, missing History record or unrelated competition mutation. Close without saving and preserve the Sider log and save/journal pair.

## Known risks

- No live registration, native-maker, category-vector, bracket-page, result or rollover behavior has been verified for this production contract.
- Later editions use current division membership in best-placed order. First-edition shuffle and regional draw contracts are not replayed as shuffled/regional draws in later editions.
- The GCC DLL is an offline artifact; the normal Zig build and FL27 executable compatibility still need confirmation on the operator environment.
- Existing stock match records on an old original cup are not proven distinguishable from this runtime's records; use a fresh career during validation.

## Checkpoint and next action

The primary worktree's Git metadata is outside the writable sandbox, so `git commit` on `feat/domestic-cups-overhaul` is unavailable (`index.lock: Permission denied`). The complete source checkpoint is committed in the independent local repository `out/checkpoints/domestic-cups-stage1.git` on ref `stage1`. The primary branch remains at `9af6658`, and the implementation remains present in the working tree.

The exact next operator action is to close FL27/Sider, install `out/domestic-runtime-lab-10/fl26swiss.dll` and `fl26swiss.lua` into the isolated lab, mount only `standard-eight`, and create one fresh `Runtime League` career. Capture the opening Competition Info, registration trace, native fixture/calendar readback and pre-round save. Do not begin with the multi-cup or staggered case.
