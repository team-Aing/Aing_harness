"""Request bodies, with size limits. Responses follow apps/web/src/lib/types.ts."""

from typing import Annotated

from aing_catalog.models import Platform
from aing_pr_engine.models import Choice, SelectedItem, Selection
from pydantic import BaseModel, ConfigDict, Field

Name = Annotated[str, Field(min_length=1, max_length=100)]
Branch = Annotated[str, Field(min_length=1, max_length=255)]
Path = Annotated[str, Field(min_length=1, max_length=500)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalyzeBody(Body):
    owner: Name
    repo: Name
    base_branch: Branch | None = None


class ItemBody(Body):
    id: Name
    units: list[Path] = Field(default_factory=list, max_length=200)


class PreviewBody(Body):
    owner: Name
    repo: Name
    base_branch: Branch
    platforms: list[Platform] = Field(max_length=2)
    items: list[ItemBody] = Field(max_length=200)
    conflict_choices: dict[Path, Choice] = Field(default_factory=dict, max_length=500)

    def selection(self) -> Selection:
        items = tuple(SelectedItem(item.id, tuple(item.units)) for item in self.items)
        return Selection(tuple(self.platforms), items, self.conflict_choices)


class PrBody(PreviewBody):
    base_sha: Name
    preview_digest: Annotated[str, Field(min_length=1, max_length=200)]
