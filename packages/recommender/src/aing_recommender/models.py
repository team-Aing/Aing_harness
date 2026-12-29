from dataclasses import dataclass
from typing import Literal

from aing_analyzer.models import Evidence

Level = Literal["strong", "possible", "not_applicable"]


@dataclass(frozen=True)
class Recommendation:
    item_id: str
    level: Level
    # Matching unit paths. Empty for `repo` items and for items that do not apply.
    units: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    # Requirement names that were not found in the closest unit.
    missing: tuple[str, ...]
