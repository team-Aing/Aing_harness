from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from aing_catalog.models import Platform

Status = Literal["added", "updated", "unchanged", "conflict", "kept"]
Choice = Literal["keep", "replace"]
# Returns the content of an existing path in the base tree.
ReadFile = Callable[[str], bytes]


class PlanError(ValueError):
    """The selection or the target repository does not allow a plan."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class BaseFile:
    sha: str
    mode: str


@dataclass(frozen=True)
class BaseTree:
    commit: str
    truncated: bool
    files: Mapping[str, BaseFile]
    # Symlinks and submodules. Nothing may be written at or below them.
    other_paths: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SelectedItem:
    id: str
    units: tuple[str, ...] = ()


@dataclass(frozen=True)
class Selection:
    platforms: tuple[Platform, ...]
    items: tuple[SelectedItem, ...]
    conflict_choices: Mapping[str, Choice] = field(default_factory=dict)


@dataclass(frozen=True)
class FileChange:
    path: str
    status: Status
    mode: str
    content: bytes
    diff: str


@dataclass(frozen=True)
class Plan:
    base_sha: str
    digest: str
    changes: tuple[FileChange, ...]
    warnings: tuple[str, ...]

    @property
    def writes(self) -> tuple[FileChange, ...]:
        return tuple(change for change in self.changes if change.status in ("added", "updated"))

    @property
    def conflicts(self) -> tuple[str, ...]:
        return tuple(change.path for change in self.changes if change.status == "conflict")
