"""Compare the rendered selection with the base tree."""

import difflib
import hashlib
import json
import re
from collections.abc import Sequence

from aing_catalog.models import Catalog, Platform

from .manifest import MANIFEST_PATH, InstalledItem, Manifest, read_manifest, write_manifest
from .models import BaseTree, FileChange, Plan, PlanError, ReadFile, Selection, Status
from .render import (
    SETTINGS_PATHS,
    RenderedFile,
    hook_entry,
    render_item,
    render_shared,
    supported_platforms,
)
from .settings import merge_hooks, merge_named_hooks

_PLATFORM_ORDER: tuple[Platform, ...] = ("claude", "codex", "antigravity")
# Unit paths come from the target repository and end up in prompts and globs.
_UNIT = re.compile(r"[\w .\-/@+()]+")


def build_plan(catalog: Catalog, base: BaseTree, read: ReadFile, selection: Selection) -> Plan:
    if base.truncated:
        raise PlanError("truncated_tree", "The repository is too large to list completely.")
    platforms = tuple(p for p in _PLATFORM_ORDER if p in selection.platforms)
    chosen = _check_selection(catalog, platforms, selection)

    rendered: dict[str, list[RenderedFile]] = {}
    shared: dict[str, RenderedFile] = {}
    hooks: dict[str, list] = {}
    for item_id, units in chosen.items():
        item = catalog.items[item_id]
        supported = supported_platforms(item, platforms)
        rendered[item_id] = render_item(item, supported, units)
        shared |= {file.path: file for file in render_shared(catalog, item, supported)}
        if item.kind == "hook":
            for platform in supported:
                hooks.setdefault(SETTINGS_PATHS[platform], []).append(hook_entry(item, platform))

    files = [file for group in rendered.values() for file in group] + list(shared.values())
    for path in [file.path for file in files] + list(hooks) + [MANIFEST_PATH]:
        _check_path(base, path)

    previous = _existing_manifest(base, read)
    installed = {item.id: item for item in previous.items}
    managed = dict(previous.shared_files)
    for item in previous.items:
        managed |= item.files

    changes = []
    kept = set(previous.kept_files)
    for file in files:
        status = _status(base, file, managed, kept, selection.conflict_choices.get(file.path))
        changes.append(_change(base, read, file, status))
        kept.discard(file.path)
        if status == "kept":
            kept.add(file.path)
    for path, entries in hooks.items():
        changes.append(_settings_change(base, read, path, entries))

    listed = {
        change.path: _blob_sha(change.content)
        for change in changes
        if change.status not in ("kept", "conflict")
    }
    items = dict(installed)
    for item_id, units in chosen.items():
        paths = {file.path for file in rendered[item_id]}
        # Files of a platform that is no longer chosen stay in the repository, so stay listed.
        old = installed[item_id].files if item_id in installed else {}
        entries = {path: sha for path, sha in old.items() if path not in paths}
        entries |= {path: listed[path] for path in paths if path in listed}
        items[item_id] = InstalledItem(item_id, catalog.items[item_id].version, units, entries)
    shared_files = {
        path: sha for path, sha in previous.shared_files.items() if path not in shared
    } | {path: listed[path] for path in shared if path in listed}

    manifest = Manifest(
        catalog.version,
        platforms,
        previous.auto_update,
        shared_files,
        tuple(kept),
        tuple(items.values()),
    )
    file = RenderedFile(MANIFEST_PATH, write_manifest(manifest))
    changes.append(_change(base, read, file, _generated_status(base, file)))
    changes.sort(key=lambda change: change.path)

    warnings = []
    retained = sorted(set(installed) - set(chosen))
    if retained:
        names = ", ".join(repr(item_id)[1:-1] for item_id in retained)
        warnings.append(f"Installed earlier and not selected now, so left unchanged: {names}")

    digest = _digest(catalog, base, platforms, chosen, selection, changes)
    return Plan(base.commit, digest, tuple(changes), tuple(warnings))


def _check_selection(
    catalog: Catalog, platforms: tuple[Platform, ...], selection: Selection
) -> dict[str, tuple[str, ...]]:
    """Validate the selection and return the units of each item, both sorted."""
    if not platforms or not selection.items:
        raise PlanError("empty_selection", "Select at least one platform and one item.")
    chosen: dict[str, set[str]] = {}
    for selected in selection.items:
        item = catalog.items.get(selected.id)
        if item is None:
            raise PlanError("unknown_item", "The selection has an unknown item.")
        if (item.scope == "unit") != bool(selected.units):
            raise PlanError("invalid_unit", f"{item.id}: units do not match the item's scope.")
        if bad := [unit for unit in selected.units if not _is_unit(unit)]:
            raise PlanError("invalid_unit", f"Unsupported directory name: {bad[0]!r}")
        if not supported_platforms(item, platforms):
            raise PlanError("unsupported_platform", f"{item.id} has no version for the platform.")
        chosen.setdefault(item.id, set()).update(selected.units)
    for item_id in sorted(chosen):
        clashes = sorted(set(catalog.items[item_id].conflicts) & set(chosen))
        if clashes:
            raise PlanError("item_conflict", f"{item_id} conflicts with {clashes[0]}.")
    return {item_id: tuple(sorted(chosen[item_id])) for item_id in sorted(chosen)}


def _is_unit(unit: str) -> bool:
    if unit == ".":
        return True
    return _UNIT.fullmatch(unit) is not None and not {"", ".", ".."}.intersection(unit.split("/"))


def _check_path(base: BaseTree, path: str) -> None:
    parts = path.split("/")
    parents = ["/".join(parts[:end]) for end in range(1, len(parts))]
    blocked = (
        path in base.other_paths
        or any(parent in base.other_paths or parent in base.files for parent in parents)
        or any(other.startswith(path + "/") for other in [*base.files, *base.other_paths])
    )
    if blocked:
        raise PlanError("blocked_path", f"Cannot write {path}: something else is in the way.")
    # Both spellings would be the same file on Windows and macOS.
    spellings = {
        "/".join(parts[:end]).lower(): "/".join(parts[:end]) for end in range(1, len(parts) + 1)
    }
    for other in [*base.files, *base.other_paths]:
        if spellings.get(other.lower(), other) != other:
            raise PlanError("blocked_path", f"Cannot write {path}: {other} differs only in case.")


def _existing_manifest(base: BaseTree, read: ReadFile) -> Manifest:
    if MANIFEST_PATH not in base.files:
        return Manifest("", (), False, {}, (), ())
    return read_manifest(read(MANIFEST_PATH))


def _status(
    base: BaseTree,
    file: RenderedFile,
    managed: dict[str, str],
    kept: set[str],
    choice: str | None,
) -> Status:
    existing = base.files.get(file.path)
    if existing is None:
        return "added"
    if file.path in kept and choice != "replace":
        return "kept"
    if existing.sha == _blob_sha(file.content):
        return _generated_status(base, file)
    if choice == "keep":
        return "kept"
    if choice == "replace" or managed.get(file.path) == existing.sha:
        return "updated"
    return "conflict"


def _generated_status(base: BaseTree, file: RenderedFile) -> Status:
    """The status of a file that is never a conflict."""
    existing = base.files.get(file.path)
    if existing is None:
        return "added"
    same = existing.sha == _blob_sha(file.content) and existing.mode == file.mode
    return "unchanged" if same else "updated"


def _settings_change(base: BaseTree, read: ReadFile, path: str, entries: list) -> FileChange:
    existing = None
    if path in base.files:
        try:
            existing = read(path).decode()
        except UnicodeDecodeError:
            raise PlanError("invalid_settings", f"{path} is not UTF-8 text.") from None
    merge = merge_named_hooks if path == SETTINGS_PATHS["antigravity"] else merge_hooks
    file = RenderedFile(path, merge(existing, entries).encode())
    return _change(base, read, file, _generated_status(base, file))


def _change(base: BaseTree, read: ReadFile, file: RenderedFile, status: Status) -> FileChange:
    diff = ""
    if status != "unchanged":
        before = read(file.path) if file.path in base.files else b""
        diff = _diff(file.path, before, file.content)
    return FileChange(file.path, status, file.mode, file.content, diff)


def _diff(path: str, before: bytes, after: bytes) -> str:
    try:
        old, new = _lines(before.decode()), _lines(after.decode())
    except UnicodeDecodeError:
        return ""
    lines = difflib.unified_diff(old, new, f"a/{path}", f"b/{path}")
    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines
    )


def _lines(text: str) -> list[str]:
    # `str.splitlines` also splits on form feeds and other characters that Git keeps in a line.
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def _blob_sha(content: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


def _digest(
    catalog: Catalog,
    base: BaseTree,
    platforms: tuple[Platform, ...],
    chosen: dict[str, tuple[str, ...]],
    selection: Selection,
    changes: Sequence[FileChange],
) -> str:
    data = {
        "base": base.commit,
        "catalog": catalog.version,
        "platforms": platforms,
        "items": chosen,
        "choices": dict(selection.conflict_choices),
        "changes": [[c.path, c.status, c.mode, _blob_sha(c.content)] for c in changes],
    }
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
