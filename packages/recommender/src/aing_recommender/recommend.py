"""Match every catalog item with the units of one analysis."""

from aing_analyzer.models import Analysis, Evidence, Unit
from aing_catalog.models import Catalog, Item

from .models import Level, Recommendation

_ORDER: dict[Level, int] = {"strong": 0, "possible": 1, "not_applicable": 2}


def recommend(catalog: Catalog, analysis: Analysis) -> tuple[Recommendation, ...]:
    units = sorted(analysis.units, key=lambda unit: unit.path)
    results = (_match(item, units) for item in catalog.items.values())
    return tuple(sorted(results, key=lambda result: (_ORDER[result.level], result.item_id)))


def _match(item: Item, units: list[Unit]) -> Recommendation:
    groups = _groups(item)
    if not groups:
        paths = tuple(unit.path for unit in units) if item.scope == "unit" else ()
        return Recommendation(item.id, "possible", paths, (), ())

    matches: dict[Level, list[tuple[str, list[Evidence]]]] = {"strong": [], "possible": []}
    for unit in units:
        if _missing(groups, unit):
            continue
        level, evidence = _support(groups, unit)
        matches[level].append((unit.path, evidence))

    for level, found in matches.items():
        if found:
            paths = tuple(path for path, _ in found) if item.scope == "unit" else ()
            evidence = dict.fromkeys(entry for _, entries in found for entry in entries)
            return Recommendation(item.id, level, paths, tuple(evidence), ())

    closest = min((_missing(groups, unit) for unit in units), key=len, default=None)
    if closest is None:
        closest = tuple("|".join(names) for _, names in groups)
    return Recommendation(item.id, "not_applicable", (), (), closest)


def _groups(item: Item) -> list[tuple[str, tuple[str, ...]]]:
    """Return (unit field, alternatives) pairs. Each pair needs one of its alternatives."""
    requires = item.requires
    groups = [("stacks", (name,)) for name in requires.all_stacks]
    if requires.any_stacks:
        groups.append(("stacks", requires.any_stacks))
    groups += [("tools", (name,)) for name in requires.tools]
    groups += [("signals", (name,)) for name in requires.signals]
    return groups


def _missing(groups: list[tuple[str, tuple[str, ...]]], unit: Unit) -> tuple[str, ...]:
    return tuple(
        "|".join(names)
        for field, names in groups
        if not set(names).intersection(getattr(unit, field))
    )


def _support(groups: list[tuple[str, tuple[str, ...]]], unit: Unit) -> tuple[Level, list[Evidence]]:
    level: Level = "strong"
    evidence: list[Evidence] = []
    for field, names in groups:
        present = set(names).intersection(getattr(unit, field))
        found = [entry for entry in unit.evidence if entry.finding in present]
        if all(entry.strength == "weak" for entry in found):
            level = "possible"
        evidence += found
    return level, sorted(evidence, key=lambda entry: (entry.file, entry.finding, entry.strength))
