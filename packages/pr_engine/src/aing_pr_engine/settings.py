"""Register harness hooks in an existing settings file."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from .models import PlanError


@dataclass(frozen=True)
class HookEntry:
    event: str
    matcher: str
    # Repository path of the script. It identifies our handler.
    script: str
    handler: dict


def merge_hooks(existing: str | None, hooks: Sequence[HookEntry]) -> str:
    data = {} if existing is None else _parse(existing.removeprefix("\ufeff"))
    changed = False
    for hook in hooks:
        changed |= _register(data, hook)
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
    """Add or update one hook. Return whether anything changed."""
    events = data.setdefault("hooks", {})
    if not isinstance(events, dict):
        raise _invalid('"hooks" in the settings file must be an object.')
    groups = events.setdefault(hook.event, [])
    if not isinstance(groups, list) or not all(_is_group(group) for group in groups):
        raise _invalid("A hook event in the settings file has an unexpected shape.")

    ours = [
        (group["hooks"], index)
        for group in groups
        for index, handler in enumerate(group["hooks"])
        if _runs(handler, hook.script)
    ]
    if any(handlers[index] == hook.handler for handlers, index in ours):
        return False
    for handlers, index in ours:
        handlers[index] = hook.handler
    if not ours:
        groups.append({"matcher": hook.matcher, "hooks": [hook.handler]})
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
