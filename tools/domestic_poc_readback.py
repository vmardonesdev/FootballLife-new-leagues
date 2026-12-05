"""Read match and calendar records from the verified Classic Domestic Cups lab."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path

from central_probe_audit import read_fixtures
from domestic_poc_preflight import ROOT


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
    args = parser.parse_args()
    lab = args.lab.resolve(strict=True)
    if lab.parent != ROOT / "out" or not args.label.replace("-", "").isalnum():
        parser.error("use a lab inside this worktree's out directory and an alphanumeric checkpoint label")
    result = checkpoint(args.pid, lab, args.label)
    output = lab / (args.label + ".json")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"{output}: {len(result['cup'])} Classic cup records")


if __name__ == "__main__":
    main()
