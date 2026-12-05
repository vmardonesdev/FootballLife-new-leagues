# Domestic Cups native viability · PoC 0–1

**Status.** Offline preflight reproduced. Live Classic control and Advanced PoC-1 are blocked. No Football Life process was launched and no live run was observed.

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
| Isolated launch and new Master League | BLOCKED — no verified lab launch and save routing | BLOCKED — same environmental gate |
| Native registration, unique identity, entrants and opening fixtures | NOT TESTED | BLOCKED — loader explicitly rejects the declared owner and there is no live runner binding |
| Calendar visibility, AI simulation and played result | NOT TESTED | NOT TESTED |
| Winner-dependent advancement | NOT TESTED | NOT TESTED |
| Seven actual matches and edition champion | NOT TESTED | NOT TESTED |
| Save/reload before a round and after a completed round | NOT TESTED | NOT TESTED |
| Next-season generation and no stale state | NOT TESTED | NOT TESTED |
| Unrelated competitions, Master League loading, day advance and anomalies | NOT TESTED | NOT TESTED |

### Exact blockers and next experiment

The prior FL27 isolation documentation refers to `central_probe_launch.ps1`, `VerifyRouting`, `leagues_live_audit.ps1` and isolated profiles. The launch scripts and a usable isolated executable/overlay were not found in the current checkout or searched local artifact folders. Existing restored profile vaults are historical evidence. The only executable located was under the live installation. In this setup the game reads its SteamID from the `sys.ini` beside that executable, and the Sider profile and CPK load order are separate. A different working directory alone establishes neither save nor overlay isolation.

Provide the earlier verified launcher and its reusable lab root, or an already provisioned FL27 lab executable with an independent SteamID and writable isolated overlay, logs and save routing. Before launch, verify the executable path and hash, distinct profile IDs for Classic and Advanced, resolved save directories, Sider configuration, loaded root and allowed writes. Keep production paths out of the write set. Reuse the prior backup and restore procedure only if it applies to that lab. Inventory and hash any existing lab configuration being replaced, then compare after restoration. Do not redirect or park the operator's active Documents tree for this PoC. Use no full game copy.

1. **Run the generated Classic control first.** Start a fresh 2026 Master League with the first club in the PoC Eight league. Record the exact team and first day. Record elapsed launch-to-career load and elapsed wall time for three ordinary day advances in the first playable week. Open Competition Info and the calendar. Record the cup ID and regulation, participants, opening fixtures and the three dates shown, plus one stock cup and one league as controls. Save before the quarter-finals, simulate the opening round, then save a second checkpoint. Follow the winners through the final and record the champion. Exit both processes, relaunch the same lab profile, and load each checkpoint once. Attempt rollover after the first edition checks.
2. **Implement an experimental caller only against the verified lab.** Make the switch PoC-specific and check the exact executable, world, regulation, edition, existing ownership and loaded records. Use `kc_register` as the reference for stage start, accidental stock entrants and `REGALL`. Use `kc_dates` for the date-vector precedent, not a new hardcoded stock regulation. Prove the candidate has no matches or conflicting stock owners, that its registration creates none on its own, and that the loaded roster and planned dates are usable. Bind the existing runner on the game thread and reserve just three kinds. Start with registration and the four quarter-finals. Fail closed on unexpected stock fixtures, missing identity, date or roster evidence. Do not arm the Join door. The current loader throws before Swiss install and Swiss separately rejects a declared staged world with status 93. Bypassing either rejection by itself leaves registration, dated calendar records and the runner callback unbound.
3. **Collect progression evidence only after registration succeeds.** Log the loaded CID, regulation, edition, day, kind, fixture ID, two entrants and match status or winner from native readback. Capture one calendar/Competition Info image for the opening and one for the final. Simulate the opening round, manually play one eligible match if practical, and compare every advancing club to its feeder result. Capture again after early and late full-process reloads and verify stable IDs and outcomes. Record a champion only when the final result is verified. For next season, require confirmed cleanup and fresh roster and edition inputs. Reuse the native dump or audit collector if it is restored with the lab and validated against that exact executable. Keep mismatch logs, stop at the first unrecoverable anomaly, and close only the two lab processes.

PoC-2 remains gated by PoC-1 runtime evidence. Original in-place replacement, full save and qualification integration, extra formats and production activation remain outside this experiment. The later presentation change from **Advanced · Planning only** to **Advanced** with a separate compatibility status remains pending.
