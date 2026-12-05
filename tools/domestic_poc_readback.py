"""Read match and calendar records from the verified Classic Domestic Cups lab."""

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


def advanced_identity_checkpoint(pid, lab, label):
    """Inspect the unloaded runner's master without registering or creating a match."""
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
        evidence["rounds"] = [row["kind"] for row in data["rounds"] if row["regulation"] == reg]
        if str(reg) in data["records"]:
            row = bytes.fromhex(data["records"][str(reg)])
            evidence["registration"] = {
                "cid": unpack_from("<I", row, 0x80)[0], "reg": unpack_from("<H", row)[0],
                "format": unpack_from("<I", row, 0x84)[0], "teams": (unpack_from("<I", row, 0x308)[0] >> 16) & 0x7f,
                "active": bool(row[0x305] & 1), "start": unpack_from("<H", row, 0x2fc)[0],
            }
    matches = list(read_fixtures(pid, (game / "FL_2027.exe").resolve(strict=True), {reg}, inspect=inspect))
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
    parser.add_argument("--advanced-identity", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve(strict=True)
    if lab.parent != ROOT / "out" or not args.label.replace("-", "").isalnum():
        parser.error("use a lab inside this worktree's out directory and an alphanumeric checkpoint label")
    if args.advanced_identity:
        result = advanced_identity_checkpoint(args.pid, lab, args.label)
    else:
        result = checkpoint(args.pid, lab, args.label)
    output = lab / (args.label + ".json")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    if args.advanced_identity:
        print(f"{output}: empty Advanced master {'observed' if result['empty_master'] else 'not established'}")
    else:
        print(f"{output}: {len(result['cup'])} Classic cup records")


if __name__ == "__main__":
    main()
