"""Plan the qualification changes that accompany removal of generated National Cups."""
from dataclasses import replace

from .. import qualification_data as Q
from ..i18n import _
from .cup_editors import CupConflict


def participation_cleanup(leagues, hosts):
    """Resolve the unambiguous named recipe chain used by Classic National Cups."""
    children = {}
    for league in leagues.values():
        if not league.get("exhibition") and not league.get("others"):
            children.setdefault(league.get("above"), []).append(league)
    cleanup = []
    for host in sorted(hosts):
        second = children.get(host, ())
        third = [child for parent in second for child in children.get(parent["name"], ())]
        joining = [child for child in third if child.get("cup_join")]
        if not joining:
            continue
        if len(second) != 1 or len(third) != 1 or leagues.get(host, {}).get("above"):
            raise CupConflict(_("%s: parallel or conflicting division links make National Cup participation ambiguous.") % host)
        cleanup.append((host, joining[0]["name"]))
    return tuple(cleanup)


def qualification_reassignments(project, recipe, hosts):
    changes, moves = {}, []
    leagues = {league["name"]: league for league in recipe.get("leagues", ())}
    config = recipe.get("concacaf") or {}
    legacy = (config.get("legacy") or {}).get("sources", {}) if config.get("version") else config.get("sources", {})
    sources = None
    for host in sorted(hosts):
        league = leagues.get(host)
        if league is None:
            raise CupConflict(_("The National Cup's associated league is no longer available."))
        ref = f"cup:{host}"
        if any(ref in rows for rows in legacy.values()):
            raise CupConflict(_("%s: this legacy CONCACAF access rule does not identify an eligible league position.") % host)
        rows = league.get("europe") or []
        marks = league.get("europe_pre") or []
        own = [(i, pair[1]) for i, row in enumerate(rows) if (pair := Q.place_key(row)) and pair[0] == 0]
        panels = [(key, target, config.get(branch, {}).get(key, ()))
                  for target, key in Q.B.concacaf.ACCESS_TARGETS.items() if (branch := Q.CONCACAF_ACCESS[key])]
        explicit = [(key, target, i) for key, target, allocations in panels
                    for i, row in enumerate(allocations) if str(row.get("source")) == ref]
        if not own and any((pair := Q.place_key(mark)) and pair[0] == 0 for mark in marks):
            raise CupConflict(_("%s: a preliminary Cup Winner assignment has no matching place.") % host)
        if not own and not explicit:
            continue
        if explicit and (own or config.get("version") != 3) or own and config.get("version") in (2, 3) and any(
                target in Q.B.concacaf.ACCESS_TARGETS for _, target in own):
            raise CupConflict(_("%s: legacy and current access tables need an explicit choice before reassignment.") % host)
        if sources is None:
            try:
                sources = Q.sources(recipe, project.base, project.confeds)
            except (OSError, ValueError, Q.B.BuildError, SystemExit) as exc:
                raise CupConflict(_("Qualification tables could not be verified: %s") % exc) from exc
        key = ("qualification", "league", host)
        source = next((s for s in sources if s.draft_key == key and s.cup and not s.invalid_link), None)
        if not source or not Q.eligible(league):
            raise CupConflict(_("%s: there is no eligible qualification table for this cup.") % host)
        related = [s for s in sources if s.draft_key == key or s.linked_to == key]
        occupied = {pair[0] for row in rows if (pair := Q.place_key(row)) and pair[0]}
        occupied.update(pair[0] for s in related for row in Q.effective(s, recipe)
                        if (pair := Q.place_key(row)) and pair[0])
        positions = [rank for rank in range(1, source.clubs + 1) if rank not in occupied]
        if len(positions) < len(own) + len(explicit):
            raise CupConflict(_("%s: the league has too few open positions for its Cup Winner places.") % host)
        replacements = {}
        assigned = iter(positions)
        for index, target in own:
            rank = next(assigned)
            if target in replacements and any(Q.place_key(mark) == (0, target) for mark in marks):
                raise CupConflict(_("%s: a preliminary-round marker matches more than one Cup Winner place.") % host)
            replacements[target] = rank
            rows = list(rows)
            rows[index] = [rank, *rows[index][1:]]
            moves.append((source.country, host, target, rank, any(Q.place_key(mark) == (0, target) for mark in marks)))
        if own:
            changes[key] = (True, rows)
        if replacements and marks:
            updated = []
            for mark in marks:
                pair = Q.place_key(mark)
                if pair and pair[0] == 0:
                    if pair[1] not in replacements:
                        raise CupConflict(_("%s: a preliminary Cup Winner assignment has no matching place.") % host)
                    mark = [replacements[pair[1]], *mark[1:]]
                updated.append(mark)
            if updated != marks:
                changes["qualification", "pre", host] = (True, updated)
        for panel, target, index in explicit:
            access_key = ("qualification", "concacaf", panel)
            prior = changes.get(access_key)
            allocations = list(prior[1] if prior else config[Q.CONCACAF_ACCESS[panel]][panel])
            rank = next(assigned)
            allocations[index] = {"source": host, "rank": rank}
            changes[access_key] = (True, allocations)
            moves.append((source.country, host, target, rank, False))
    if changes:
        proposed = Q.preview(recipe, changes)
        available = [replace(source, cup=False) if source.kind == "league" and source.key in hosts else source
                     for source in sources]
        if errors := Q.validate_changes(recipe, proposed, changes, available):
            raise CupConflict("\n".join(errors))
    return changes, tuple(moves)
