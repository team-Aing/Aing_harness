from pathlib import Path

from aing_analyzer.rules import SIGNALS, STACKS, TOOLS
from aing_catalog.loader import load_catalog

CATALOG = Path(__file__).parents[2] / "catalog"


def test_real_catalog_uses_known_requirement_names():
    unknown = {}
    for item in load_catalog(CATALOG).items.values():
        requires = item.requires
        names = (
            set(requires.all_stacks + requires.any_stacks) - STACKS
            | set(requires.tools) - TOOLS
            | set(requires.signals) - SIGNALS
        )
        if names:
            unknown[item.id] = sorted(names)

    assert unknown == {}
