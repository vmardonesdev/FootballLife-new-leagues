# Domestic Cups native viability · PoC 0–1

**Status.** The isolated FL27 Classic lab launched and loaded the DomesticPoC overlay. Native readback verified the matched Classic cup's registration and opening schedule in the new August 1, 2026 Master League. Quarter-final results and winner advancement passed on September 26. Final completion and post-round recovery remain unverified. The isolated Advanced overlay loaded its empty master in-game. Stage start succeeded on August 4, but active registration was not established. The stock door refusal has since been traced offline. Direct creation remains unverified.

## Evidence audit

| Evidence | Classification and relevance |
| --- | --- |
| Classic National Cup | Verified offline. `leaguebuilder.national_cups` uses `mkcup` for the registered rows and entrants. The generated world uses the existing `dates` path. The matched control below used normal Classic Build. |
| Advanced ownership | Verified offline. `stage_advanced_domestic_cups` allocates a new identity or stages the retained original identity. `domestic_owner` is a declaration. Swiss validates it before installation and rejects execution. The Join suppression door is unarmed. |
| Advanced runner | Verified offline. `domestic_knockout_init`, `dk_plan_rounds`, `dk_step` and `dk_recover` bind the graph and reconcile fixtures by regulation, kind, date, participants and results. `DOMESTIC_NATIVE_IO` wraps existing match, calendar and winner routines. Its create path requires an active master and rejects explicit rules and return legs. Production has no caller. |
| Earlier live controls | The local CONCACAF validation ledger records isolated FL27 careers through fixtures, finals, reload and a second Leagues Cup edition. It also describes Copa Chile (CID 56, regulation 68) as the stock presentation control. That is prior evidence for specific regional modules and packages. No live Domestic Advanced verification has been performed. [Validation ledger](leagues-cup-ui-validation.md) |
| Career identity | Prior replay notes and the kept-winner regression document stale promotion winners from separate careers sharing a club, calendar date and profile. Use one disposable career per profile and reconcile native results on reload before accepting a winner cache. [Career identity and journal limits](concacaf.md#career-identity-and-journal-limits) |
| Pinned beta and draft research | PR #156 and pinned beta `c2ea7dba` supply the Carabao-specific `kc_register`, `kc_make_kind`, `kc_dates`, `kc_winners` and `kc_new_edition` precedent. PR #171 at `e5d2bba` supplies `tcup` configuration, date and result hooks and examples of retaining an original identity. Contributor play reports and observed UI limitations belong to their builds. The prior Domestic Workstream 1 research pins both drafts and records the season, duplicate registration and partial-write caveats. |
| Hypothesis under test | A single newly allocated master with no Classic registration can use the installed engine's stage/registration and date services to run the existing Advanced graph. Per-kind fixture readback may suffice for same-edition recovery when a fresh process binds the same plan. Both require live proof. |
| Unknown | Loaded hook signatures and ordering, safe empty-master registration, knockouts appearing in native UI, calendar occupancy, playable and AI matches, champion publication, save association, and rollover. |

## Fixture and preflight

The two disposable worlds use the same eight generated San Marino clubs in **PoC Eight** (CID **130**, regulation **11**). On the extracted FL27 27.1.2 tables, the two cups independently receive CID **131**, regulation **255** in their respective worlds. The Classic control registers eight entrants and emits `dates 255 like=23` from `ENGLAND_D1_CUP`. The Advanced source world has no Classic cup. Its staged candidate appends exactly one empty competition/regulation pair, leaves all existing rows and entries byte-identical to that source world, and emits claim `domestic_owner 1 1 131:255:0` in the evidence. Flag zero requests no ownership transfer or stock suppression. Never mount the two worlds together.

The Advanced packet contains eight ordered clubs and three rounds with four, two and one ties. Pairing is deterministic and later ties reference the actual prior winners. Single-leg native defaults only. Live dates and kind allocation must be verified against the loaded master, match table and calendar. No date inferred from the offline plan is approved for live use.

The installed `FL_2027.exe` reports 27.1.2 and has SHA-256 `ef263e8533d7bf1470c7e67b33a3ccdb5b31114bdf57ea47c3cb75b6a09642d1`. The three required Swiss install signatures matched on disk at RVAs `0x13f3e00` (GEN), `0x157f810` (DATE) and `0x13f3c30` (GROUP). This read-only check does not cover other required hooks, patched process memory or a successful install. FL26 was exercised only in the ownership harness.

From the source worktree, use Python 3.11+ with the existing Builder dependencies. The optional executable check also uses Capstone.

```powershell
python tools/domestic_poc_preflight.py --tables '<read-only unpacked FL27 pesdb>' --output out/native-poc01-repro --exe '<FL_2027.exe>'
```

Use a fresh output directory. `evidence.json` includes the recipes, matched field, ownership declaration, Advanced wire packet, bracket, table hashes and executable evidence. The Classic and no-cup control Builds are scratch artifacts. The Advanced staged tables are hashed in memory and are not installed or published. This run included no game installation copy, changes to game files, saves, settings or overlays in use.

**Offline verification.** The two generated worlds and preflight assertions passed. Domestic Python discovery passed 38 tests and skipped six LuaJIT loader tests because Lupa was unavailable to the current interpreter. The separate Qt workspace script passed 121 checks. The native ownership harness passed five scenarios, the Join door harness passed, and the runner passed with both two-byte and four-byte match IDs. DevKit validation reported zero errors and warnings, and all 26 workflow checks passed. Scratch fixture timings were excluded from the Master League comparison.

## Live acceptance ledger

| Runtime checkpoint | Classic control | Advanced PoC-1 |
| --- | --- | --- |
| Isolated launch | PASS — FL27 window, exact lab process and overlay, native save resolver and day hook verified | NOT TESTED |
| New Master League | PASS — operator created the lab career as PoC Eight 01 and reported August 1, 2026 | NOT TESTED |
| Native registration, identity, entrants and opening fixtures | PASS — master CID 131/regulation 255, eight unique clubs, four quarter-finals and three later single-leg records | PARTIAL — empty master loaded and stage start succeeded. Active registration failed under the current probe; no participants or fixtures were created. |
| Calendar registration | PASS — all seven IDs occurred once on their recorded dates | NOT TESTED |
| AI simulation and result registration | PASS — all four quarter-finals simulated, including PoC Eight 01's 4–2 result | NOT TESTED |
| Winner-dependent advancement | PASS — quarter-final winners populated both semi-finals | NOT TESTED |
| Seven actual matches and edition champion | NOT TESTED | NOT TESTED |
| Save/reload before a round and after a completed round | NOT TESTED | NOT TESTED |
| Next-season generation and no stale state | NOT TESTED | NOT TESTED |
| Unrelated competitions, Master League loading, day advance and anomalies | NOT TESTED | NOT TESTED |

### Recovered infrastructure and verified lab

QOL retains the CONCACAF launcher and its native auditor. Historical `Verify` failed on a missing `amd_ags_x64.dll`. Its package also lacks the game executable. The ML Performance reference profile still contains the older 458,910,720-byte executable with SHA-256 beginning `64382330`. SteamID 20271127, that executable, and its saves were left untouched. The small-candidate package lacks an executable. Neither historical package was launched.

The new Classic lab is under worktree `out/domestic-poc-lab/FL27`. It uses a single approved copy of the current 27.1.2 executable, copies of the existing Classic modules and Sider, and junctions to the same shared `Data` and `download` archives used by the historical lab. It has only the generated DomesticPoC overlay. The launcher hashes the lab files and checks shared junction targets. Preparation generated the per-world region headings against the real executable. The Classic Build retained CID 131, regulation 255 and `dates 255 like=23`.

The native save resolver selected `OneDrive\\Documentos\\SPGAME\\Football Life\\20279901\\save` in the interactive account after the unused SteamID was seeded from two experimental setup files. The managed shell resolved a different Documents directory, so run profile and launch verification in the same interactive Windows account that will play the game. No production or research profile was moved. The first lab launch produced a responsive **SP Football Life 2027** window, PID 18536. Its Sider log identified the local DomesticPoC root, 8,042 applied caps patches, and the Swiss day hook installed at `0x141314fc0`. A read-only audit of that executable and PID reported zero fixtures for the three target regulations before creating a career. The audit rejected a PID belonging to another executable.

From the worktree, reproduce the one-time lab setup with the following commands. Reuse the existing lab and profile for resumption. Supply the local production game path for read-only inputs, the extracted FL27 tables and the historical QOL `validation/profile-seed` directory.

```powershell
.\\tools\\domestic_poc_lab.ps1 -Mode Prepare -GameSource $Game -Tables $Tables -Python $Python
.\\tools\\domestic_poc_lab.ps1 -Mode SeedProfile -Seed $Seed
.\\tools\\domestic_poc_lab.ps1 -Mode VerifyRouting
.\\tools\\domestic_poc_lab.ps1 -Mode Launch
python tools/domestic_poc_readback.py --pid <reported-PID> --label classic-before-quarter-finals
```

The readback reuses the Central American Cup's exact-process guard and native scanner. It records IDs, dates, participants, matches, results, score-derived winners, calendar membership and control fixture counts. The pre-career result and filtered startup trace are retained in the lab directory. For later cleanup, close the lab game and Sider. `-Mode ArchiveProfile` checks the ownership token and verifies hashes of the moved lab profile. It has not been run on the live lab. Leaving the lab stopped and its profile intact preserves evidence for resumption.

### Classic checkpoint on August 1, 2026

The operator saw all eight clubs and four quarter-final pairings in Competition Info. Loaded regulation 255 had CID 131, format 3 and exactly the same eight clubs. Native readback linked four quarter-final slots to match IDs 71020–71023 on September 25, 2026. The two semi-final records (71024–71025, March 28, 2027) and final (71026, May 16, 2027) had the game's unset participant sentinel and valid feeder keys. All seven were single-leg records and each appeared exactly once in the correct calendar bucket. No result was present. The same snapshot contained 56 PoC Eight league fixture records. Copa Chile had no fixture records in this career snapshot, so it is outside this live comparison.

The lab retains `classic-2026-08-01-open.json` and `classic-2026-08-01-registration.json`. The next checkpoint is immediately after the September 25 quarter-finals. Keep the August 1 save separate so both states can be compared during recovery.

### Classic checkpoint on September 26, 2026

All four quarter-finals were marked played. Native readback confirmed PoC Eight 01 beat PoC Eight 04 4–2. The four winners populated the two semi-finals as 01–06 and 02–03. All seven match IDs, dates and calendar buckets matched the reloaded opening checkpoint. The final remained pending. This clears the proportionate Classic control gate. The Mode B log confirms a September 22 stop and does not establish that the module itself skipped the September 25 fixtures. The Swiss log reports skipped callback days, so a live Advanced writer must tolerate gaps and should be tested with Fast Forward unarmed first. Evidence is in `out/domestic-poc-lab/classic-mode-b-2026-09-26.json`.

### Advanced identity probe

Use `domestic_poc_preflight.py --stage-identity-probe` to produce a detached overlay with the empty CID 131/regulation 255 master and no Classic registration for that slot. The three staged tables round-trip and unrelated rows remain byte-identical. The existing Advanced Build guard is unchanged. This overlay carries no runtime ownership declaration and must only be mounted in the isolated lab with a new profile. It is a read-only identity experiment, so neither an empty loaded row nor a successful first boot proves active registration.

The launcher now supports `-Mode SelectIdentity` and `-Mode SelectClassic` while both processes are closed. An offline switch to Identity, back to Classic, and then back to Identity passed verification each time. Classic SteamID 20279901 and its overlay were preserved. The native resolver verified the independent route for 20279902. Use `-Identity` for SeedProfile, VerifyRouting and Launch after selecting the identity overlay. Identity mode omits Fast Forward.

In the first identity run, Sider loaded only `DomesticPoCAdvancedIdentity`. The direct native startup snapshot from PID 9588 found CID 131, regulation 255, knockout format 3, start sentinel 65535, inactive state, zero participants, zero round records and zero matches. The snapshot is `out/domestic-poc-lab/advanced-empty-master-startup.json`. This establishes table loading before career creation. A second native snapshot at the hub in the fresh 2026 Master League found the same inactive CID 131/regulation 255, no participants, no round records and no matches. See `advanced-empty-master-career.json` in the lab. Use `domestic_poc_readback.py --advanced-identity --pid <lab-PID> --label advanced-empty-master`. The probe rejects the Classic profile. The next writer still needs a scoped start and registration sequence, a date-vector contract, and the existing runner bound to the verified native callback.

### One-shot native registration probe

The lab-only DLL compiles with `DOMESTIC_POC_REGISTER` and calls its probe from the installed Swiss day hook. It requires the lab executable suffix, exact SteamID 20279902 in local sys.ini, verified native save route, lab marker, the exact eight-club league roster, the inactive master, zero fixtures, and no conflicting cup owner. It attempts one scoped `start_stage` and calls `REGALL_RVA` only if the master still has zero participants and zero fixtures. A failed or partial attempt stops for inspection. The production ownership guards are unchanged. No stock fixture suppression, fixture creation, date-vector mutation, runner progression or second attempt is enabled.

```powershell
zig cc -shared -target x86_64-windows-gnu -O2 -DDOMESTIC_POC_REGISTER -fno-sanitize=undefined -o out/native-poc01-tests/fl26swiss-poc-register.dll tools/native/fl26swiss.c -lkernel32
.\tools\domestic_poc_register.ps1 -Mode Enable
.\tools\domestic_poc_lab.ps1 -Mode Launch -Identity
```

Save the empty Advanced career in its own checkpoint and close both lab processes before enabling the probe. Reload that checkpoint. Inspect the `DOMESTIC_POC_REGISTER` log and native master at the next hub. If the day hook has not yet run, advance one normal day. Stop before saving any result from the probe. `-Mode Disable` restores the lab's original loader configuration after both processes close.

### August 4 registration result and pause point

The 2026 pre-probe save loaded under SteamID 20279902 with the master still empty and inactive. On the first normal advance, the Swiss day hook called `start_stage` for regulation 255 on internal day 213. It returned 1. The readback at the August 4 hub found the same CID 131 and knockout format 3 with start year `2026`, active bit clear, zero clubs, zero rounds and zero matches after the scoped `register_all` call. The Join summary reported one registration entry, one door refusal and zero builds. The summary does not name a refusal reason. Stage start is verified. Active registration did not succeed in this run.

Evidence is in `out/domestic-poc-lab/advanced-registration-after-load.json`, `advanced-registration-august-04.json` and the current lab Sider log. Both game and Sider were closed without saving after the attempt. The pre-probe Advanced save and the independent Classic save remain in profiles 20279902 and 20279901 respectively. The lab still selects the Advanced identity overlay with the one-shot registration loader enabled. The original identity loader and Classic configuration remain recoverable through the existing lab commands. No profile was archived or moved.

### Registration refusal investigation

The observed refusal is the stock season-builder gate. Rechecked the retained Advanced identity package offline, including the FL27 27.1.2 executable SHA-256 above, overlay manifest, archive junctions and four Swiss hook signatures. The August 4 readback and Sider log are the live evidence for this diagnosis. The lab was kept stopped and the pre-probe checkpoint was preserved.

| Call or state | Evidence for CID 131 / regulation 255 |
| --- | --- |
| Loaded identity | `FL_ADV_POC8` uses region 26, the `BELGIUM_CUP` prototype, knockout format 3 and zero entry rows. CID 131 is the competition identity. The 16-bit argument to the stage, registration and door calls is regulation 255. |
| Stage start | `start_stage(0, 255)` calls `0x141590420(255)`. On the first normal advance of the loaded August-start save, day 213, it returned 1 and the master start-year field at `+0x2fc` changed from 65535 to 2026. The probe reached `register_all` with zero clubs and fixtures. After the call, `record[0x305] & 1` was clear and rounds and matches were still empty. |
| Registration | `REGALL_RVA` is `0x1343bf0`. At VA `0x141343c43` it checks the regulation exists in the loaded array. It passes the same regulation to the door at `0x141343c56`. It then calls `0x141350b40` for scheduling, with no branch on the door result. The scheduler exits its round loop immediately for a master with no round records. |
| Join and native door | `door_pre` passes through non-owned calls outside the builder. The logged `door 1 (refused 1, ours 0)` includes a `door_post` invocation, which only runs after the native door returns. The native function at `0x1413ac170` looks up the regulation with `0x1414bc860`. At `0x1413ac1b7–0x1413ac1c2` it tests bit 8 of the 32-bit value loaded at `+0x304` (`record[0x305] & 1`) and returns false at `0x1413ac1b0` when clear. This accounts for the refusal using the matched record and retained flags. The trace did not capture the register at the branch itself. The format-3 builder call at `0x1413ac269` is downstream of the bit test. Neither the empty club list nor a date-vector check runs in this door before that predicate. |

#### Comparison with the Carabao reference

The pinned [PR #156 source](https://github.com/Matozanato/FootballLife-new-leagues/blob/9ba3304b6df6f5e7be38db83981464b465bf4d3c/tools/native/fl26swiss.c#L7538) uses the same `start_stage(0, reg)` call and `register_all(0, &vec_u16)` with one regulation and `end == capacity == begin + 1`. `kc_register` guards repeat registration by season and existing matches. It clears any clubs populated by stage start, flushes, and invokes the stock registration routine. The isolated probe requires the roster to stay empty at stage start. In the observed run its list was already empty, so both sequences reach registration with an empty list. The reference's registered log describes the call and match count, without checking the door return or master bit.

`kc_make` runs inside the configured `kc_window`, from the fill day through the day before the fixture. `kc_make_kind` passes packed club handles to `0x1413f54b0` with a kind, leg and zero-based tie index. It repairs the slot and match participants as needed and schedules each match through `0x141350290`. `kc_make` then publishes the round's clubs and rebuilds scheduling. `kc_dates` supplies per-kind and per-leg dates by rewriting a vector borrowed from regulation 17. In the Advanced lab, the day-213 probe ran only the start and registration calls. Its identity overlay deliberately has no configured dates, cup owner, or runner for 255. The PR author reports three FL27 seasons and mid-tournament reload success. The test world's table inputs, Lua patches and at-door flags were not published, so its exact region flags, date-vector state and door result cannot be matched to this lab. [Author's test report](https://github.com/Matozanato/FootballLife-new-leagues/pull/156)

#### Acceptance decision

The bit is a genuine prerequisite for **stock** door admission. In the pinned executable it is absent from the direct maker path inspected here. That path checks the regulation and the supplied participant vector, allocates a match, and looks up or creates a round and tie slot. Its round allocation checks record membership and capacity. The old expectation of an active empty master after `register_all` is therefore too strict as a proxy for whether direct creation can work. The current `domestic_native_create` adapter explicitly checks the bit, independently of the native maker. Creating a record, scheduling it, and making the fixture work in Master League remain separate acceptance checks. The reference does not establish the bit value its own master had at that point.

The maker can allocate a match before round or tie allocation fails. The direct test below exercises one complete creation with a verified date and free capacity. A production path still needs partial-write recovery, progression and save coverage. PoC-2 stays gated on the applicable runtime evidence.

**Task telemetry.** DevKit v0.3.0 compact bootstrap. Local rollout `rollout-2026-12-05T17-35-23-01a247eb-28c2-7491-84c2-c66264d758e3.jsonl`, turn 2, started at `2026-12-05T20:40:58.133Z`, GPT-6.2 Sol / medium, zero manual interventions. Final duration and reconciled usage are available from `scripts/report-codex-usage.ps1 -Path $rollout -Turn 2` once the turn closes.

### Isolated direct single-leg fixture

The retained Advanced checkpoint on profile `20279902` passed this one-fixture test. The v0.3.0 offline preflight and the launcher verified the pinned FL27 27.1.2 executable, manifest, Advanced overlay and interactive save route. The lab-only DLL used `DOMESTIC_POC_REGISTER` and `DOMESTIC_POC_DIRECT` together. It checked the loaded maker, scheduler, stage-start and rebuild signatures, the installed club-list trampoline, and the live match, round and calendar layouts. The operator loaded the retained PoC Eight checkpoint and advanced one normal day. The probe ran on internal day 213.

| Check | Result |
| --- | --- |
| Identity and date | CID 131/regulation 255, knockout kind `0x2e`. Club IDs 71582 and 71583 resolved to canonical handles `45e78001` and `45e7c002`. The live calendar and match table identified August 12, 2026, internal day 223, as empty, with neither club playing within two days. |
| Allocation | Native match 71352 used the reserved free match record. Round index 693 contained one tie at index zero and no second leg. Independent readback found both participants and the unplayed single-leg flag. |
| Calendar and protection | Exactly one calendar occurrence at day 223. All other match records, round records and calendar days matched the probe's before/after fingerprints through creation, scheduling and rebuild. Readback found 56 league fixtures for regulation 11 and one fixture for regulation 255. |
| Club list and rebuild | The active bit was clear after creation and scheduling. The probe then followed the `kc_make` order, publishing the two round participants and rebuilding the user's schedule. The schedule owner returned to club 71581, and the matched fixture remained intact. The active bit was set by this final readback. These observations bound the bit transition to publication/rebuild; the probe did not sample between those calls. |
| Checkpoint | Both lab processes were closed without saving. SHA-256 comparisons against the pre-run copies confirmed that `ML00000000` and `fl26swiss-state.bin` were unchanged. The original registration DLL and manifest were restored and verified. |

This demonstrates direct creation and scheduling before stock admission for the tested Advanced master. The fixture was an AI tie. Player-fixture presentation, progression, and recovery from a partial allocation or a save remain untested. Production guards were left in place. Live readback is in `out/domestic-poc-lab/direct-fixture-verified.json` and the retained log is `out/advanced-direct/direct-fixture-sider.log`.

**Task telemetry.** DevKit v0.3.0. Local rollout `rollout-2026-12-05T17-35-23-01a247eb-28c2-7491-84c2-c66264d758e3.jsonl`, turn 3, started at `2026-12-05T20:46:46.823Z`, GPT-6.2 Sol / high. One operator intervention loaded the checkpoint and advanced one day. Use the DevKit reporter for reconciled duration and usage after turn closure.

### Eight-club quarter-finals and player-routing stop

The lab-only knockout build (`DOMESTIC_POC_REGISTER` and `DOMESTIC_POC_KNOCKOUT`) reused the canonical eight-club graph and the pinned `kcup` knockout kinds `0x33`, `0x34`, and `0x35`. It stages one entire round per write checkpoint, checks all fixture and round links before publication, and reconstructs feeder winners from played native matches before creating a later round. On recovery it rejects a partial round, orphan match, conflicting date, wrong opponent, or later round without completed feeders. The edition transition requires native cleanup of the old master and records before fresh creation. Recovery, advancement and rollover logic have yet to pass live acceptance.

The retained Advanced checkpoint loaded under profile 20279902. DevKit v0.3.0 preflight and live signature and capacity checks passed. On internal day 213 the opening batch created four single legs under CID 131/regulation 255, kind `0x33`, in native round row 693. Independent readback found exactly one calendar entry for each fixture on internal day 223, August 12, 2026.

| Tie | Native match | Canonical matchup |
| --- | --- | --- |
| 0 | 71352 | 71581 vs 71589 |
| 1 | 71353 | 71584 vs 71585 |
| 2 | 71354 | 71582 vs 71588 |
| 3 | 71355 | 71583 vs 71586 |

All eight clubs were published to the master, with the user club 71581 first. The active bit was set after publication and the rebuild returned the controller schedule owner to 71581. Unrelated match records, round records, and calendar days passed the batch fingerprint checks. Regulation 11 retained 56 fixtures.

**Player routing failed.** The global calendar contained match 71352, but controller 0's day-223 schedule entry was empty (`ffffffff3700000003000000ffffffff`). The operator reported missing or incorrect Competition Info presentation, and the native snapshot had no selected competition or regulation. The launch remained on ordinary advancement with Fast Forward off. No fixture was played or simulated.

The pinned FL27 schedule rebuild at VA `0x14158c820` calls the regulation date-vector reader at `0x14158ca89`. It checks for a matching round kind and leg at `0x14158cb6d` and `0x14158cb78` before calling the controller schedule writer at `0x14158cb82`. The empty vector bypasses that writer. The identity overlay provides no date declaration for 255, and the lab module had only written match dates and the global calendar. This identifies the contract to test next. Supply a lab-only regulation-255 date vector with one record per already scheduled kind and single leg 2, using the pinned `kc_dates` allocation and fill pattern. Recheck both controller placement and Competition Info independently. The presentation failure has no confirmed cause yet.

Both lab processes were closed before match day without saving. The original save and journal matched their recorded hashes, and the original registration probe and manifest passed verification after restoration. The quarter-final sibling evidence is `out/domestic-poc-lab/knockout-quarter-finals-open.json` and `out/advanced-knockout/knockout-quarter-finals-sider.log`. Semi-finals, final, champion, save/reload, season rollover, manual play, and Mode B simulation remain pending.

**Task telemetry.** DevKit v0.3.0. Local rollout `rollout-2026-12-05T17-35-23-01a247eb-28c2-7491-84c2-c66264d758e3.jsonl`, turn 4, started `2026-12-05T21:28:21.474Z`, GPT-6.2 Sol / high. One operator intervention loaded the checkpoint, advanced and checked Competition Info. Final reconciled usage and duration are available through the DevKit reporter after turn closure.

### Regulation 255 date vector and presentation stop

**Player routing passed.** The date hook in the lab-only knockout build now derives one date record per completed native round allocation. It uses the planned kinds `0x33`, `0x34` and `0x35`, checks that every linked single-leg match in a round has the same date, and returns leg 2. In the replay it emitted `day 223 / kind 0x33 / leg 2`. Controller 0's day-223 entry changed from empty to `b816ff0033000000020000000040e745`. The entry identifies the short match word of 71352, regulation 255, kind `0x33`, leg 2 and the canonical controller club 71581. The linked fixture gives the opponent 71589, PoC Eight 08, on August 12, 2026. The operator independently saw the cup in the calendar.

**Competition Info failed independently.** The operator found no PoC Eight Cup entry in Competition Info. The corresponding native snapshot had no selected competition or regulation. This leaves cup enumeration or selection as the next check. Trace CID 131's entry into the Competition Info competition list before adapting the pinned `kcup` menu and tie-page hooks, which operate after a competition is selected. Both checkpoints are required before match-day progression.

All four match IDs, round and tie records, opponents, league control counts and global calendar entries matched the previous opening snapshot. The current batch also passed its unrelated match, round and calendar fingerprints.

The hook is compiled only for the isolated knockout probe and scoped to the verified Advanced profile and loaded CID 131/regulation 255 master. It calls the original native date function with regulation 17 and the caller's vector, following the pinned [`kc_dates` implementation](https://github.com/Matozanato/FootballLife-new-leagues/blob/9ba3304b6df6f5e7be38db83981464b465bf4d3c/tools/native/fl26swiss.c#L7763). Two live calls each returned 38 source records in an allocation with room for 42. The hook wrote one record in place and shortened the logical end. The buffer and capacity pointers remain engine-owned, and the hook keeps no pointer after return. The pinned rebuild frees its returned buffer through the native destructor call at `0x14158ce74`. The vector size checks run before any copy. Only kind `0x33` was live-tested because later rounds were not reached.

The lab was closed before match day without saving, both save and journal hashes matched the accepted checkpoint, and the registration-only lab module and manifest were restored. After the live run, the failure guard was tightened to leave malformed vector headers untouched. The final module compiled successfully. The independent readbacks are `out/domestic-poc-lab/knockout-date-vector-opening.json` and `out/domestic-poc-lab/knockout-date-vector-presentation.json`. The Sider trace is `out/advanced-knockout-dates/knockout-date-vector-sider.log`. Manual play, Mode B simulation, later rounds, reload and rollover remain pending.

**Task telemetry.** DevKit v0.3.0. Local rollout `rollout-2026-12-05T17-35-23-01a247eb-28c2-7491-84c2-c66264d758e3.jsonl`, turn 5, started at `2026-12-05T21:37:44.342Z`, GPT-6.2 Sol / high. One operator intervention covered the independent calendar and Competition Info check. Final reconciled usage and duration are available through the DevKit reporter after turn closure.

### Competition Info region correction

The matched Classic and Advanced tables use the same CID 131, regulation 255 and knockout format 3 in separate worlds. Classic `FL_011_CUP` is in region 29 with PoC Eight and eight entry rows. Advanced `FL_ADV_POC8` is in region 26 and has zero entry rows before club publication. The retained Classic runtime evidence verifies that the cup was presented. It does not contain a raw phase mask snapshot. The live Advanced record resolved CID 131 at `+0x80`, region 26 at `+0x2fe`, legacy region 26 at `+0x30c`, and masked phase `0x01000000` at `+0x308`. The league master was CID 130 in region 29.

The installed FL27 code at `0x1414ce2d4` reads the full live region at `+0x2fe`; its comparison at `0x1414ce2e0` determines whether it appends the regulation ID. Live `0x1415789c0` category tracing returned 255 in region 26. In region 29, the target count was zero both before and after the Swiss category filter. The phase/helper checks at return sites `0x140accdc5`, `0x140acd635` and `0x140c6a6f7` returned visible for 255. The omission occurred in native region selection. The phase mask `0x11000000` and technical-helper rules described by the pinned [Swiss source](https://github.com/Matozanato/FootballLife-new-leagues/blob/5b26951bff037b014947931ab208db8e7eeeba2c/tools/native/fl26swiss.c#L9775) were not responsible.

The installed category and phase entry points had the Swiss jumps at `0x1415789c0` and `0x1414cfb20`. The category list call at `0x140accd82` and the picker at `0x140c6a69e` still called the native category entry, with the Swiss hook in place. The preview call at `0x140acd5e9` detoured through ConfGroups and reached the same Swiss hook. `0x140acd3f0` supplies the category label and picture. Live vectors contained regulation IDs, with CID resolved from the record, consistent with pinned [ConfGroups](https://github.com/Matozanato/FootballLife-new-leagues/blob/5b26951bff037b014947931ab208db8e7eeeba2c/tools/native/fl26confgroups.c#L935).

The optional lab build `DOMESTIC_POC_CI` adds exactly one regulation 255 to the caller-owned region-29 category vector. It requires the verified Advanced profile, the exact active knockout master and its paired league, and the installed region-read and vector-append signatures. It uses the native u16 vector push and checks the existing entries' fingerprint. Checks for phase and helper exclusions still apply. Native region 26, the master record and the production ownership guards stay unchanged. The operator confirmed that PoC Eight Cup and all four correct quarter-finals were visible using the existing menu and round view, so the `kcup` selected-cup hooks were unnecessary. Readback selected CID 131 and matched all four fixture, tie, player route and calendar records against the prior opening snapshot.

Opening evidence is `out/domestic-poc-lab/knockout-competition-info-open.json`.

**Task telemetry.** DevKit v0.3.0, rollout `rollout-2026-12-05T17-35-23-01a247eb-28c2-7491-84c2-c66264d758e3.jsonl`, opening investigation turn 6 started at `2026-12-05T21:47:18.091Z`. The operator confirmed the presentation after the interruption in turn 7, which started at `2026-12-05T21:53:25.038Z`. Both selected GPT-6.2 Sol / high. Use the DevKit reporter for reconciled usage at each closed boundary.

### 2026 competition completion and retained saves

The operator simulated the user quarter-final through the normal game menu. Native match 71352 recorded PoC Eight 01 losing 0–1 to PoC Eight 08. The four verified quarter-final winners fed the August 20 semi-finals, matches 71388 (08 vs 04) and 71389 (02 vs 06). Winners 08 and 06 fed match 71390 on August 28. PoC Eight 06 (club 71586) won the final 2–0. Native readback shows all seven played single legs and one calendar entry per match. This verifies the champion from the final result.

The operator saved the completed competition in slot 2 (`ML00000001`). The file and its matching journal were copied and hash-verified under `out/advanced-knockout-ci/`. Slot 1 (`ML00000000`) still matched the original checkpoint hash. The full-process restart enabled the existing Mode B module in the Advanced lab only, with its two guard signatures verified offline. The module remained unarmed for the completed-slot recovery and separate manual replay.

Evidence is in `out/domestic-poc-lab/knockout-quarter-finals-simulated.json`, `out/domestic-poc-lab/knockout-2026-champion.json`, and `out/advanced-knockout-ci/knockout-2026-first-run-sider.log`.

Full-process reload of slot 2 reproduced the same seven match IDs, three round records, participants, scores, and calendar entries. The runner recovered champion 71586 from the saved native results. The operator then loaded original slot 1 and manually played the August 12 quarter-final, also losing 0–1 to PoC Eight 08. Separate snapshots and the operator confirmation distinguish the simulated and manually played tests of this same opening tie. Other results changed on replay, and the runner paired those replay winners in its semi-finals and final. Fast Forward was unarmed for this checkpoint. Evidence is in `out/domestic-poc-lab/knockout-2026-champion-reloaded.json` and `out/domestic-poc-lab/knockout-manual-replay.json`.

### Mode B rollover stop

The live Fast Forward hook armed Mode B on the unsaved replay, from August 21, 2026 to August 7, 2027. It logged 250 accepted continuations and disarmed at the target. Native date readback confirmed August 7, 2027 (day 218). The replay had already produced champion 71582 from its seven results.

The runner stopped with `prior edition records survived rollover`. The active CID 131/regulation 255 master still reported start year 2026, two clubs, all three 2026 round records, and all seven played 2026 fixtures. It created zero 2027 cup fixtures. The next investigation is a regulation-255 edition cleanup contract covering the exact prior-round, match and calendar links before allocating a new edition. The pinned `kc_new_edition` path is the comparison point.

Both processes closed without saving the rollover. Slot 1 and completed slot 2 matched their respective backup hashes. The shared Swiss journal had changed during simulation. The rollover journal was copied and hash-verified in the evidence directory, then the verified slot-2 journal was restored. The registration-only DLL, Sider configuration and manifest were restored and verified. Production ownership guards were preserved.

Rollover readback is `out/domestic-poc-lab/knockout-2027-rollover-stop.json`. Live logs, the verified slot-2 checkpoint and both journal copies are under `out/advanced-knockout-ci/`.

**Progression telemetry.** Turn 7 contained the confirmed Competition Info result and four operator checkpoints for the simulated quarter-final, separate final save, completed-slot reload with manual replay, and Mode B rollover. The DevKit reporter can reconcile usage and duration after turn closure. The reporter returned unavailable usage for the interrupted turn 6.

### 2027 rollover and opening reload

The lab-only rollover follows [the pinned `kc_season_of`, `kc_fresh`, `kc_ties` and `kc_new_edition`](https://github.com/Matozanato/FootballLife-new-leagues/blob/9ba3304b6df6f5e7be38db83981464b465bf4d3c/tools/native/fl26swiss.c#L7457). The fixture date and the reference's season boundary identify the edition. The probe reconstructs all seven prior ties and the champion before clearing the three stale slot lists and resetting the counts. It retains the native master and round kinds. Because this lab's global calendar retained the old links, retirement removes exactly the seven verified full match IDs from their checked date buckets. Other entries keep their order. All match records are fingerprinted across retirement, and legacy 16-bit tie words are resolved through the expanded-ID lookup.

From completed slot 2, Mode B reached its August 8, 2027 target. The live probe preserved 2026 champion 71586 and all seven historical match IDs, dates, participants and results, and removed their seven stale calendar links. It reused quarter-final row 693, verified free match capacity and low-word alias safety, and created matches 71356–71359 for August 10, each appearing exactly once in the global calendar. Controller 0 linked match 71356 to regulation 255, quarter-final kind `0x33` and single-leg kind 2. The loaded master still reports its native start field as 2026; the dated links identify the current edition.

Saving the opening to slot 3 and returning to the title screen before reloading it preserved all eleven match records, current slot links, results, and calendar placement. The runner recovered four pending 2027 ties in place. The native save format normalized unused high bits in the tie keys and unset feeder words; the recognized tie indices and feeder sentinels stayed equivalent. The slot-3 file and journal were copied and verified.

Opening and reload evidence is in `out/domestic-poc-lab/knockout-2027-rollover-first.json` and `out/domestic-poc-lab/knockout-2027-opening-reloaded.json`.

After replaying the August 10 quarter-finals from slot 3, the runner used winners 71589, 71585, 71588 and 71583 to create semi-finals 71495 and 71496 on August 25. Both appeared once in the calendar. Independent readback matched all seven 2026 results and verified that none of their old calendar links returned. The 2027 results and fixtures are in `out/domestic-poc-lab/knockout-2027-quarter-final-results.json`; the trace is in `out/advanced-knockout-rollover/rollover-sider.log`.

Both lab processes were closed without saving the later results. Slots 1, 2 and 3 matched their verified hashes, the slot-3 opening journal was verified, and the baseline registration-only module, manifest and lab configuration were restored. The next live checkpoint is the 2027 semi-finals. No 2027 final or champion was tested.

**Deferred presentation issue.** The reported completed Competition Info bracket shows only the final. The rollover test verified the prior quarter-final and semi-final results directly in native history even after their stale slots were reused. Full historical bracket presentation is tracked separately from the native rollover.

**Task telemetry.** DevKit v0.3.0, rollout `rollout-2026-12-05T17-35-23-01a247eb-28c2-7491-84c2-c66264d758e3.jsonl`, turn 8 started at `2026-12-05T22:12:09.719Z`, GPT-6.2 Sol / medium. The operator handled the Mode B transition, opening-slot save/reload, and quarter-final progression. Use the DevKit reporter for reconciled duration and usage after closure.

### Previously planned experiment sequence

The original loader still intentionally rejects staged ownership to prevent Advanced writes without an execution contract. The matched on-disk `DAYCHK` bytes and actual install trace identify `daychk_handler` after the engine's day callback as the candidate for serialized game-thread execution. The Lua file-open tick is unsuitable as the primary trigger because native notes show it can miss days under Fast Forward. A later experimental caller should log and check thread identity, timeline and edition, and re-run recovery before creating anything after a reload. Bind only the exact new regulation in a lab-specific binary, with a separate experimental SteamID. The installed day hook verifies the entry point on this build. It does not prove Advanced registration or safe writes.

1. **Run the generated Classic control first.** Start a fresh 2026 Master League with **PoC Eight 01** (club 71581) in the **PoC Eight** league under San Marino. Record the exact team and first day. Record elapsed launch-to-career load and elapsed wall time for three ordinary day advances in the first playable week. Open Competition Info and the calendar. Record the cup ID and regulation, participants, opening fixtures and the three dates shown, plus one stock cup and one league as controls. Save before the quarter-finals, simulate the opening round, then save a second checkpoint. Follow the winners through the final and record the champion. Exit both processes, relaunch the same lab profile, and load each checkpoint once. Attempt rollover after the first edition checks.
2. **Implement an experimental caller only against the verified lab.** Make the switch PoC-specific and check the exact executable, world, regulation, edition, existing ownership and loaded records. Use `kc_register` as the reference for stage start, accidental stock entrants and `REGALL`. Use `kc_dates` for the date-vector precedent, not a new hardcoded stock regulation. Prove the candidate has no matches or conflicting stock owners, that its registration creates none on its own, and that the loaded roster and planned dates are usable. Bind the existing runner on the game thread and reserve just three kinds. Start with registration and the four quarter-finals. Fail closed on unexpected stock fixtures, missing identity, date or roster evidence. Do not arm the Join door. The current loader throws before Swiss install and Swiss separately rejects a declared staged world with status 93. Bypassing either rejection by itself leaves registration, dated calendar records and the runner callback unbound.
3. **Collect progression evidence only after registration succeeds.** Log the loaded CID, regulation, edition, day, kind, fixture ID, two entrants and match status or winner from native readback. Capture one calendar/Competition Info image for the opening and one for the final. Simulate the opening round, manually play one eligible match if practical, and compare every advancing club to its feeder result. Capture again after early and late full-process reloads and verify stable IDs and outcomes. Record a champion only when the final result is verified. For next season, require confirmed cleanup and fresh roster and edition inputs. Reuse the native dump or audit collector if it is restored with the lab and validated against that exact executable. Keep mismatch logs, stop at the first unrecoverable anomaly, and close only the two lab processes.

PoC-2 remained gated by PoC-1 runtime evidence while this experiment was active. Original in-place replacement, full save and qualification integration, extra formats and production activation were outside this PoC. The Stage 1 continuation below supersedes the old planning-only UI status while preserving this runtime evidence as the baseline.

## Stage 1 engine continuation

The PoC evidence above remains the runtime baseline and is not superseded by offline tests. The Stage 1 implementation now supplies a separate per-cup Builder contract, independent native runners, two-legged and staggered formats, annual membership refresh, scoped rollover cleanup and general Competition Info exposure. Builder no longer blocks valid FL27 knockout cups.

The consolidated four-world laboratory and operator checklist are in
[domestic-runtime-stage1.md](domestic-runtime-stage1.md). The V1-frozen laboratory is
`out/domestic-runtime-lab-v1c/`; no game process was launched and the retained PoC
profiles were not changed. Earlier Stage 1 evidence and laboratories remain preserved.
