"""Read match and calendar records from the verified Domestic Cups lab."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path
import re
from struct import unpack_from

from central_probe_audit import read_fixtures
from domestic_poc_preflight import ROOT


def advanced_identity_checkpoint(pid, lab, label, *, direct=False, knockout=False):
    """Inspect the Advanced master without writing to the game process."""
    from leagues_probe import inspect_competition_info

    game = lab / "FL27"
    sider = game / "SiderAddons"
    if not re.search(r"(?mi)^SteamID\s*=\s*20279902\s*$", (game / "sys.ini").read_text(encoding="ascii")):
        raise ValueError("The Advanced identity probe requires the separate profile 20279902")
    log = (sider / "sider.log").read_text(encoding="utf-8", errors="replace")
    if not any("DomesticPoCAdvancedIdentity" in line for line in log.splitlines() if "Using cpk.root:" in line):
        raise ValueError("Sider did not log the detached Advanced overlay")

    cid, reg = 131, 255
    evidence = {"label": label, "pid": pid, "registration": None, "rounds": []}

    def inspect(mem, block):
        if not block:
            raise SystemExit("The native competition block is unavailable. Load the isolated Master League first.")
        data = inspect_competition_info(mem, block, {reg})
        rounds = [row for row in data["rounds"] if row["regulation"] == reg]
        evidence["rounds"] = [row["kind"] for row in rounds]
        if direct or knockout:
            evidence["round_details"] = rounds
        if knockout:
            evidence["competition_info"] = dict(cid=data["competition"], regulation=data["regulation"])
            code = mem.read(0x140AED7B0, 8)
            user_code = mem.read(0x140AC8FE3, 7)
            if not code.startswith(b"\x44\x0f\xb7\x89") or not user_code.startswith(b"\x48\x8d\x8e"):
                raise ValueError("Unknown controller schedule layout")
            schedule = block + unpack_from("<I", code, 4)[0] + 0xC
            evidence["user_handle"] = mem.u32(block + unpack_from("<I", user_code, 3)[0])
            evidence["schedule_owner"] = mem.u32(schedule + 4)
            evidence["schedule_raw"] = mem.read(schedule + 8, 365 * 16).hex()
        if str(reg) in data["records"]:
            row = bytes.fromhex(data["records"][str(reg)])
            evidence["registration"] = {
                "cid": unpack_from("<I", row, 0x80)[0], "reg": unpack_from("<H", row)[0],
                "format": unpack_from("<I", row, 0x84)[0], "teams": (unpack_from("<I", row, 0x308)[0] >> 16) & 0x7f,
                "active": bool(row[0x305] & 1), "start": unpack_from("<H", row, 0x2fc)[0],
            }
            if direct or knockout:
                evidence["club_handles"] = [
                    unpack_from("<I", row, 0x170 + 4 * i)[0]
                    for i in range(min(evidence["registration"]["teams"], 48))
                ]
    executable = (game / "FL_2027.exe").resolve(strict=True)
    if direct or knockout:
        ids, days = [], []
        native = list(read_fixtures(pid, executable, {11, 68, reg},
                                    match_ids=ids, day_lists=days, inspect=inspect))
        matches = [row for row in native if row[0] == reg]
        evidence["fixture_counts"] = Counter(row[0] for row in native)
        evidence["fixtures"] = [
            dict(match=mid, kind=kind, date=ymd, flags=flags, home=home, away=away,
                 calendar_days=[day for day, entries in enumerate(days)
                                for entry in entries if entry == mid],
                 score=score if flags & 0x40 else None)
            for mid, (rid, kind, ymd, flags, home, away, score) in zip(ids, native) if rid == reg
        ]
        marker = "DOMESTIC_POC_KO:" if knockout else "DOMESTIC_POC_DIRECT:"
        evidence["probe_log"] = [line for line in log.splitlines() if marker in line]
        if knockout:
            evidence["competition_info_log"] = [
                line for line in log.splitlines() if "DOMESTIC_POC_CI:" in line
            ]
            schedule_raw = bytes.fromhex(evidence.pop("schedule_raw"))
            user = evidence["user_handle"] >> 14
            for fixture in evidence["fixtures"]:
                for day in fixture["calendar_days"]:
                    if user in (fixture["home"], fixture["away"]):
                        entry = schedule_raw[16 * day:16 * (day + 1)]
                        match_word, regulation_word = unpack_from("<HH", entry)
                        fixture["user_schedule"] = dict(match_word=match_word,
                                                        regulation_word=regulation_word, raw=entry.hex())
        if direct and evidence["registration"] and len(evidence["fixtures"]) == len(evidence["round_details"]) == 1:
            fixture = evidence["fixtures"][0]
            round_row = evidence["round_details"][0]
            registration = evidence["registration"]
            clubs = evidence.get("club_handles", [])
            try:
                expected_day = (date(*fixture["date"]) - date(fixture["date"][0], 1, 1)).days
            except ValueError:
                expected_day = None
            slots = round_row["slots"]
            evidence["direct_checks"] = {
                "master": registration["cid"] == cid and registration["reg"] == reg
                and registration["format"] == 3 and registration["start"] == 2026,
                "inactive_during_creation": any(
                    "fixture verified" in line and line.endswith("active 0")
                    for line in evidence["probe_log"]
                ),
                "completed_publication": any(
                    f"PASS match {fixture['match']} round {round_row['index']} " in line
                    and line.endswith(f"active {int(registration['active'])}")
                    for line in evidence["probe_log"]
                ),
                "club_list": [club >> 14 for club in clubs] == [71582, 71583],
                "fixture": fixture["kind"] == 0x2e and fixture["flags"] & 0x70 == 0x20
                and (fixture["home"], fixture["away"]) == (71582, 71583),
                "calendar": expected_day is not None and fixture["calendar_days"] == [expected_day],
                "round_and_tie": round_row["kind"] == 0x2e and len(slots) == 1
                and slots[0]["match_ids"] == (fixture["match"] & 0xffff, 0xffff)
                and (slots[0]["key"] >> 22) & 0x1f == 0
                and list(slots[0]["clubs"]) == clubs,
            }
    else:
        matches = list(read_fixtures(pid, executable, {reg}, inspect=inspect))
    evidence["matches"] = len(matches)
    evidence["empty_master"] = (evidence["registration"] ==
                                {"cid": cid, "reg": reg, "format": 3, "teams": 0, "active": False, "start": 65535}
                                and not evidence["rounds"] and not matches)
    return evidence


def checkpoint(pid, lab, label):
    manifest = json.loads((lab / "classic-lab.json").read_text(encoding="utf-8-sig"))
    if manifest["Profile"] != "20279901":
        raise ValueError("This is not the dedicated Classic profile")
    executable = (lab / "FL27" / "FL_2027.exe").resolve(strict=True)
    with executable.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest().upper() != manifest["Files"][r"FL27\FL_2027.exe"]:
            raise ValueError("The lab executable changed")
    ids, days = [], []
    regs = {11, 68, 255}  # matched league and cup, and the untouched Copa Chile control
    rows = list(read_fixtures(pid, executable, regs, match_ids=ids, day_lists=days))
    relevant = {mid for mid, row in zip(ids, rows) if row[0] == 255}
    calendar_days = defaultdict(list)
    for day, listing in enumerate(days):
        for mid in listing:
            if mid in relevant:
                calendar_days[mid].append(day)
    cup = []
    for mid, (reg, kind, ymd, flags, home, away, score) in zip(ids, rows):
        if reg != 255:
            continue
        played = bool(flags & 0x40)
        winner = None
        if played and home and away and not flags & 0x10:
            totals = (sum(score[:2]), sum(score[3:5]))
            decision = (totals[0] - totals[1]) or (score[2] - score[5])
            winner = home if decision > 0 else away if decision < 0 else None
        cup.append(dict(match=mid, kind=kind, date=date(*ymd).isoformat() if all(ymd) else None,
                        home=home, away=away, flags=flags, played=played, score=score if played else None,
                        score_winner=winner, calendar_day_offsets=calendar_days[mid]))
    return dict(label=label, pid=pid, fixture_counts=dict(Counter(row[0] for row in rows)),
                cup=sorted(cup, key=lambda m: (m["date"] or "", m["match"])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--lab", type=Path, default=ROOT / "out" / "domestic-poc-lab")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--advanced-identity", action="store_true")
    mode.add_argument("--advanced-direct", action="store_true")
    mode.add_argument("--advanced-knockout", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve(strict=True)
    if lab.parent != ROOT / "out" or not args.label.replace("-", "").isalnum():
        parser.error("use a lab inside this worktree's out directory and an alphanumeric checkpoint label")
    if args.advanced_identity or args.advanced_direct or args.advanced_knockout:
        result = advanced_identity_checkpoint(args.pid, lab, args.label, direct=args.advanced_direct,
                                              knockout=args.advanced_knockout)
    else:
        result = checkpoint(args.pid, lab, args.label)
    output = lab / (args.label + ".json")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    if args.advanced_direct or args.advanced_knockout:
        print(f"{output}: {result['matches']} Advanced fixture(s)")
    elif args.advanced_identity:
        print(f"{output}: empty Advanced master {'observed' if result['empty_master'] else 'not established'}")
    else:
        print(f"{output}: {len(result['cup'])} Classic cup records")


if __name__ == "__main__":
    main()
