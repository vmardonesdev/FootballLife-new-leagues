"""Generate a separate offline Advanced domestic cup validation laboratory."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from unittest.mock import patch

import flpaths
import leaguebuilder as B
import lbplayers

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = (ROOT / "out" / "domestic-poc-lab" / "FL27" / "SiderAddons" / "livecpk" /
                "DomesticPoC" / "common" / "etc" / "pesdb")


def cup(code, league, *, divisions=1, legs=1, rounds=3, draw="fixed", seed=None):
    source = {"added": league}
    sources = [source]
    if divisions > 1:
        sources.append({"added": "Runtime Second", "entry_round": 2})
    request = {
        "kind": "league",
        "code": code,
        "name": code.replace("FL_ADV_", "Runtime ").replace("_", " ").title(),
        "format": "knockout",
        "divisions": sources,
        "draw": {"method": draw} | ({"seed": seed} if seed is not None else {}),
    }
    if legs == 2:
        request["round_rules"] = [{"legs": 2} for _ in range(rounds)]
    return request


CASES = {
    "standard-eight": {
        "leagues": [{"name": "Runtime League", "country": "San Marino", "clubs": 8, "legs": 2}],
        "advanced_domestic_cups": [cup("FL_ADV_LAB8", "Runtime League")],
    },
    "nine-with-byes": {
        "leagues": [{"name": "Runtime League", "country": "San Marino", "clubs": 9, "legs": 2}],
        "advanced_domestic_cups": [cup("FL_ADV_LAB9", "Runtime League")],
    },
    "irregular-and-two-leg": {
        "leagues": [{"name": "Runtime League", "country": "San Marino", "clubs": 9, "legs": 2}],
        "advanced_domestic_cups": [
            cup("FL_ADV_LAB9", "Runtime League"),
            cup("FL_ADV_LAB2L", "Runtime League", legs=2, rounds=4, draw="random", seed=29),
        ],
    },
    "staggered-multiple-and-classic": {
        "leagues": [
            {"name": "Runtime League", "country": "San Marino", "clubs": 8, "legs": 2, "cup": True},
            {"name": "Runtime Second", "country": "San Marino", "clubs": 9, "legs": 2,
             "above": "Runtime League", "exchange": 1},
        ],
        "advanced_domestic_cups": [
            cup("FL_ADV_STAG", "Runtime League", divisions=2, draw="random", seed=17),
            cup("FL_ADV_ALSO", "Runtime League"),
        ],
    },
}


def build_case(output, base, name, settings):
    game = output / name
    sider = game / "SiderAddons"
    sider.mkdir(parents=True)
    (sider / "sider.ini").write_text("[sider]\n", encoding="utf-8")
    recipe = dict(settings, world="Runtime " + name, pack_faces=False)
    with patch.object(B, "is_fl27", return_value=True), \
            patch("flpaths.EXE", str(game / "FL_2027.exe")), \
            patch.object(lbplayers, "player_portraits", lambda *_args, **_kwargs: None), \
            patch.object(lbplayers, "coach_portraits", lambda *_args, **_kwargs: None), \
            patch.object(B, "pictures", lambda *_args, **_kwargs: None), \
            patch.object(B, "picture_jobs", lambda *_args, **_kwargs: ([], {}, 0)):
        B.use_game(str(game))
        plan = B.plan(recipe, str(base))
        world = Path(B.build(plan, str(base), str(game)))
    cup_rows = []
    for item in plan.get("advanced_domestic_cups", []):
        cup_rows.append({
            "code": item["code"],
            "cid": item["cid"],
            "reg": item["reg"],
            "participants": item["participant_count"],
            "rounds": len(item["knockout"]["rounds"]),
            "matches": item["knockout"]["matches"],
            "divisions": item["divisions"],
            "draw": item["draw"],
            "formats": item.get("round_rules") or "one leg by default",
        })
    world_text = (world / "fl26world.txt").read_text(encoding="utf-8")
    contracts = [line for line in world_text.splitlines() if line.startswith("domestic_cup data=")]
    if len(contracts) != len(cup_rows):
        raise ValueError("%s: world has %d contracts for %d cups" %
                         (name, len(contracts), len(cup_rows)))
    return {
        "world": str(world.relative_to(output)),
        "recipe": recipe,
        "cups": cup_rows,
        "contract_words": [len(line.split("=", 1)[1].split(",")) for line in contracts],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE,
                        help="Read-only generated pesdb directory")
    parser.add_argument("--game", type=Path,
                        help="FL27 lab folder to unpack read-only tables into the new laboratory")
    parser.add_argument("--output", type=Path, default=ROOT / "out" / "domestic-runtime-lab")
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT / "out" not in output.parents:
        parser.error("output must be inside this worktree's own out folder")
    if output.exists():
        parser.error("output already exists; preserve it and choose a new directory")
    base = args.base.resolve(strict=True)
    output.mkdir(parents=True)
    if not (base / "Country.bin").is_file():
        game = args.game.resolve(strict=True) if args.game else base.parents[5]
        print("Unpacking read-only game tables from", game, flush=True)
        unpacked = output / "unpacked"
        unpacked.mkdir()
        base = Path(B.unpack_tables(str(game), str(unpacked))).resolve(strict=True)
    evidence = {"runtime": "not launched", "base": str(base), "cases": {}}
    for name, settings in CASES.items():
        print("Building", name, flush=True)
        evidence["cases"][name] = build_case(output, base, name, settings)
    with (output / "manifest.json").open("w", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2)
        stream.write("\n")
    artifacts = {
        ROOT / "sider" / "experimental" / "fl26swiss.lua": "fl26swiss.lua",
        ROOT / "out" / "native-v1" / "fl26swiss.dll": "fl26swiss.dll",
    }
    evidence["artifacts"] = {}
    for source, name in artifacts.items():
        if not source.is_file():
            raise FileNotFoundError(source)
        shutil.copy2(source, output / name)
        evidence["artifacts"][name] = sha256(source.read_bytes()).hexdigest()
    with (output / "manifest.json").open("w", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2)
        stream.write("\n")
    print(output / "manifest.json")


if __name__ == "__main__":
    main()
