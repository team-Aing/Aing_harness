import hashlib

import pytest
from aing_catalog.models import Catalog, HookTrigger, Item
from aing_pr_engine.models import BaseFile, BaseTree, SelectedItem, Selection


def _item(
    item_id, kind, files, platforms=("claude", "codex", "antigravity"), scope="repo", **extra
):
    return Item(
        id=item_id,
        kind=kind,
        version="1.0.0",
        area="base",
        platforms=platforms,
        summary=f"{item_id} summary",
        scope=scope,
        files=files,
        **extra,
    )


ITEMS = (
    _item(
        "review",
        "skill",
        {"claude/SKILL.md": "Review {{scope}}.\n", "codex/SKILL.md": "Codex review {{scope}}.\n"},
        scope="unit",
        shared=("style.md",),
    ),
    _item(
        "helper",
        "agent",
        {
            "claude/agent.md": (
                "---\nname: helper\ndescription: Use it.\ntools: Read, Bash\n---\nagent\n"
            ),
            "codex/agent.toml": 'a = "b"\n',
        },
    ),
    _item(
        "paths",
        "rule",
        {"claude/rule.md": "---\npaths: {{paths}}\n---\n# Paths\n"},
        platforms=("claude", "antigravity"),
        scope="unit",
    ),
    _item(
        "guard",
        "hook",
        {"hook.mjs": "process.exit(0);\n"},
        hook=HookTrigger("PreToolUse", "Bash"),
    ),
    _item("rival", "agent", {"claude/agent.md": "rival\n"}, ("claude",), conflicts=("helper",)),
)


class Repo:
    """A base tree held in memory."""

    def __init__(self):
        self.files: dict[str, tuple[bytes, str]] = {}
        self.other_paths: set[str] = set()
        self.truncated = False

    def add(self, path, content, mode="100644"):
        data = content.encode() if isinstance(content, str) else content
        self.files[path] = (data, mode)

    def tree(self):
        files = {
            path: BaseFile(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), mode)
            for path, (data, mode) in self.files.items()
        }
        return BaseTree("c0ffee", self.truncated, files, frozenset(self.other_paths))

    def read(self, path):
        return self.files[path][0]

    def apply(self, plan):
        for change in plan.writes:
            self.files[change.path] = (change.content, change.mode)


@pytest.fixture
def repo():
    return Repo()


@pytest.fixture
def catalog():
    return Catalog(
        "1.0.0",
        {item.id: item for item in ITEMS},
        shared={"style.md": "style\n", "antigravity.mjs": "run\n"},
    )


@pytest.fixture
def select():
    def build(*items, platforms=("claude",), choices=None):
        selected = tuple(
            SelectedItem(item) if isinstance(item, str) else SelectedItem(item[0], tuple(item[1:]))
            for item in items
        )
        return Selection(platforms, selected, choices or {})

    return build
