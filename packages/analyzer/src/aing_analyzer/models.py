from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Literal

Strength = Literal["strong", "weak"]


@dataclass(frozen=True)
class FileEntry:
    path: str
    size: int


@dataclass(frozen=True)
class Snapshot:
    """One commit: every file path, plus the contents of selected files."""

    commit: str
    files: tuple[FileEntry, ...]
    truncated: bool
    contents: Mapping[str, str]


@dataclass(frozen=True)
class Evidence:
    finding: str
    file: str
    strength: Strength


@dataclass(frozen=True)
class Unit:
    path: str
    stacks: tuple[str, ...]
    tools: tuple[str, ...]
    signals: tuple[str, ...]
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class Analysis:
    commit: str
    partial: bool
    units: tuple[Unit, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
