"""Register harness hooks in an existing settings file."""

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from .models import PlanError


@dataclass(frozen=True)
class HookEntry:
    event: str
    matcher: str
    # Repository path of the script. It identifies our handler.
    script: str
    handler: dict


def merge_hooks(existing: str | None, hooks: Sequence[HookEntry]) -> str:
    return _merge(existing, hooks, _register)


def merge_named_hooks(existing: str | None, hooks: Sequence[HookEntry]) -> str:
    """The same for Antigravity, whose file maps a name to the events of one hook."""
    return _merge(existing, hooks, _register_named)


def _merge(
    existing: str | None,
    hooks: Sequence[HookEntry],
    register: Callable[[dict, HookEntry], bool],
) -> str:
    data = {} if existing is None else _parse(existing.removeprefix("\ufeff"))
    changed = False
    for hook in hooks:
        changed |= register(data, hook)
    if existing is not None and not changed:
        return existing
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        text.encode()
    except (UnicodeEncodeError, RecursionError):
        raise _invalid("The settings file cannot be written back.") from None
    return text


def _parse(text: str) -> dict:
    try:
        data = json.loads(text, object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError):
        raise _invalid("The settings file is not valid JSON or repeats a key.") from None
    if not isinstance(data, dict):
        raise _invalid("The settings file must hold a JSON object.")
    return data


def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    # Rewriting the file would silently drop all but the last value.
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate key")
    return data


def _register(data: dict, hook: HookEntry) -> bool:
    """Add one hook unless its script is already registered. Return whether it was added."""
    events = data.setdefault("hooks", {})
    if not isinstance(events, dict):
        raise _invalid('"hooks" in the settings file must be an object.')
    groups = events.setdefault(hook.event, [])
    if not isinstance(groups, list) or not all(_is_group(group) for group in groups):
        raise _invalid("A hook event in the settings file has an unexpected shape.")

    # The user may have added a timeout or another command to our handler, so it is never rewritten.
    if any(_runs(handler, hook.script) for group in groups for handler in group["hooks"]):
        return False
    groups.append({"matcher": hook.matcher, "hooks": [hook.handler]})
    return True


def _register_named(data: dict, hook: HookEntry) -> bool:
    name = f"harness-{PurePosixPath(hook.script).stem}"
    # The user may have changed or disabled our hook, so it is never rewritten.
    if name in data:
        return False
    # Only tool events have matchers.
    entry = {"matcher": hook.matcher, "hooks": [hook.handler]} if hook.matcher else hook.handler
    data[name] = {hook.event: [entry]}
    return True


def _is_group(group: object) -> bool:
    if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
        return False
    return all(isinstance(handler, dict) for handler in group["hooks"])


def _runs(handler: dict, script: str) -> bool:
    args = handler.get("args")
    parts = [handler.get("command"), *(args if isinstance(args, list) else [])]
    text = " ".join(part for part in parts if isinstance(part, str))
    text = re.sub("[\"']", "", text.replace("\\", "/"))
    return re.search(rf"(?<![\w.-]){re.escape(script)}(?![\w.-])", text) is not None


def _invalid(message: str) -> PlanError:
    return PlanError("invalid_settings", message)
