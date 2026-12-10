"""Prepare the PoC 0--1 fixtures offline. Never installs or launches anything."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from unittest.mock import patch

import domestic_knockout as K
import fl26world as W
import leaguebuilder as B
import mkleague as M


ROOT = Path(__file__).resolve().parents[1]
LEAGUE = "PoC Eight"
CUP = "PoC Eight Cup"
CODE = "FL_ADV_POC8"
TABLES = ("Competition.bin", "CompetitionRegulation.bin", "CompetitionEntry.bin")


def build_control(output, base, classic):
    game = output / ("classic" if classic else "candidate-source")
    sider = game / "SiderAddons"
    sider.mkdir(parents=True)
    (sider / "sider.ini").write_text("[sider]\n", encoding="utf-8")
    recipe = {"world": "DomesticPoC", "leagues": [
        {"name": LEAGUE, "country": "San Marino", "clubs": 8, "legs": 2, "cup": classic}
    ]}
    # The scratch directory has no executable or installed runtime.
    with patch.object(B, "is_fl27", return_value=True), patch("flpaths.EXE", str(game / "FL_2027.exe")):
        B.use_game(str(game))
        plan = B.plan(recipe, str(base))
        world = Path(B.build(plan, str(base), str(game)))
    return recipe, plan, world


def tables(world):
    return world / "common" / "etc" / "pesdb"


def inspect_executable(path):
    # Reuse the shipped read-only PE reader. A disk match says nothing about
    # patches already applied by Sider or the other modules at runtime.
    import boundscan
    import flpaths

    flpaths.EXE = str(path)
    data, sections, _base = boundscan.image()
    source = (ROOT / "tools/native/fl26swiss.c").read_text(encoding="utf-8")
    anchors = {}
    for name in ("GEN", "DATE", "GROUP", "DAYCHK"):
        rva = int(re.search(rf"#define {name}_RVA\s+(0x[0-9a-f]+)", source, re.I)[1], 16)
        signature = re.search(rf"SIG_{name}\[\d+\]\s*=\s*\{{([^}}]+)\}}", source)[1]
        expected = bytes(int(value, 16) for value in re.findall(r"0x[0-9a-f]+", signature, re.I))
        raw = next((raw + rva - va for _, va, vs, raw, size in sections
                    if va <= rva and rva - va + len(expected) <= min(vs, size)), None)
        actual = data[raw:raw + len(expected)] if raw is not None else b""
        anchors[name] = dict(rva=hex(rva), expected=expected.hex(), disk=actual.hex(), match=actual == expected)
    return dict(sha256=sha256(data).hexdigest(), bytes=len(data), anchors=anchors)


def prepare(output, base, edition, stage_identity_probe=False):
    classic_recipe, classic, classic_world = build_control(output, base, True)
    recipe, control, source_world = build_control(output, base, False)
    source_db = tables(source_world)
    source_tables = tuple(M.load(source_db, name) for name in TABLES)
    league = control["leagues"][0]
    lineage = league["cid"], league["rid"]
    classic_league = classic["leagues"][0]
    if lineage != (classic_league["cid"], classic_league["rid"]):
        raise ValueError("The control and candidate do not share a league identity")
    clubs = B.competition_entry_teams(source_tables[2])[lineage[0]]
    classic_cup = classic_league["own_cup"]
    classic_entrants = B.competition_entry_teams(M.load(tables(classic_world), TABLES[2]))[classic_cup["cid"]]
    if len(clubs) != 8 or sorted(clubs) != sorted(classic_entrants):
        raise ValueError("The control and candidate do not share an eight-club field")
    classic_world_text = (classic_world / "fl26world.txt").read_text(encoding="utf-8")
    date_line = next(line for line in classic_world_text.splitlines() if line.startswith(f"dates {classic_cup['reg']} "))

    recipe["advanced_domestic_cups"] = [
        {"kind": "national", "code": CODE, "name": CUP, "format": "knockout", "divisions": [{"added": LEAGUE}]}
    ]
    candidate = B.plan(recipe, str(base))
    stage, ledger, owners = B.stage_advanced_domestic_cups(
        candidate, source_db, legacy_regs=B.cup_regs(control.get("cup_ids") or {})
    )
    if tuple(bytes(table[:len(prior)]) for table, prior in zip(stage, source_tables)) != source_tables:
        raise ValueError("Staging altered an unrelated competition or entry")
    if [len(after) - len(before) for before, after in zip(source_tables, stage)] != [M.COMP, M.REG, 0]:
        raise ValueError("Staging must append exactly one empty competition and regulation")
    pair = ledger["advanced:" + CODE]
    reg = pair["reg"]
    cup = candidate["advanced_domestic_cups"][0]
    words = K.knockout_payload(cup, owners, reg, edition,
                               {lineage[1]: {"edition": edition, "cid": lineage[0], "clubs": clubs}})
    rounds = cup["knockout"]["rounds"]
    if [len(row["ties"]) for row in rounds] != [4, 2, 1] or any(row["byes"] for row in rounds):
        raise ValueError("Expected a seven-fixture single-elimination bracket")
    evidence = {
        "runtime": "not tested", "edition_label": edition, "league": {"cid": lineage[0], "reg": lineage[1]},
        "classic": {"recipe": classic_recipe, "world": str(classic_world.relative_to(output)),
                    "cid": classic_cup["cid"], "reg": classic_cup["reg"], "entrants": classic_entrants,
                    "dates_template": classic_cup["like"], "date_declaration": date_line},
        "advanced": {"recipe": recipe, **pair, "owner_declaration": W.domestic_owner_line(owners),
                     "words": words, "bracket": cup["knockout"], "calendar": "unbound",
                     "staged_table_sha256": {name: sha256(table).hexdigest() for name, table in zip(TABLES, stage)}},
    }
    if stage_identity_probe:
        # Detached overlay for proving what the native engine loads. It has
        # neither a Classic cup nor a live ownership declaration or runner.
        world_text = (source_world / "fl26world.txt").read_text(encoding="utf-8")
        if re.search(rf"(?m)^\s*(?:domestic_owner\b|(?:dates|ccup)\s+{reg}\b)", world_text):
            raise ValueError("The identity probe contains a live cup registration directive")
        M.write_tables(str(source_world), *stage)
        restored = tuple(M.load(source_db, name) for name in TABLES)
        if restored != tuple(map(bytes, stage)):
            raise ValueError("The detached identity probe did not round-trip")
        evidence["advanced"]["identity_probe"] = str(source_world.relative_to(output))
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", type=Path, required=True, help="Read-only unpacked FL27 pesdb")
    parser.add_argument("--output", type=Path, required=True, help="New directory inside the worktree's out folder")
    parser.add_argument("--exe", type=Path, help="Optional read-only FL27 executable signature check")
    parser.add_argument("--edition", type=int, default=2026, help="Fixture label, independent of any live career")
    parser.add_argument("--stage-identity-probe", action="store_true",
                        help="Write the empty Advanced master into a detached overlay for read-only inspection")
    args = parser.parse_args()
    output = args.output.resolve()
    scratch = ROOT / "out"
    if scratch.resolve() != scratch or scratch not in output.parents:
        parser.error("output must be inside the worktree's own out folder")
    if not 1990 <= args.edition <= 2200:
        parser.error("edition must be between 1990 and 2200")
    base = args.tables.resolve(strict=True)
    if output == base or base in output.parents:
        parser.error("output must be separate from read-only tables")
    output.mkdir(parents=True, exist_ok=False)
    evidence = prepare(output, base, args.edition, args.stage_identity_probe)
    if args.exe:
        evidence["executable"] = inspect_executable(args.exe.resolve(strict=True))
    with (output / "evidence.json").open("w", encoding="utf-8") as stream:
        evidence["input_table_sha256"] = {}
        for name in TABLES:
            with (base / name).open("rb") as table:
                evidence["input_table_sha256"][name] = file_digest(table, "sha256").hexdigest()
        json.dump(evidence, stream, indent=2)
        stream.write("\n")
    print(f"Offline evidence: {output / 'evidence.json'}")


if __name__ == "__main__":
    main()
