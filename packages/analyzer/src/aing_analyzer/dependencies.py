import json
import re
import tomllib
from collections.abc import Iterable
from pathlib import PurePosixPath

import yaml
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name


class DependencyParseError(ValueError):
    """The file exists but its content cannot be understood."""


def parse_dependencies(path: str, text: str) -> frozenset[str]:
    """Return declared package names. Python names are normalized."""
    name = PurePosixPath(path).name
    try:
        if name == "pyproject.toml":
            return _pyproject(tomllib.loads(text))
        if name == "package.json":
            return _package_json(json.loads(text))
        if name in ("environment.yml", "environment.yaml"):
            return _conda(yaml.safe_load(text) or {})
    except (ValueError, TypeError, AttributeError, RecursionError, yaml.YAMLError) as error:
        raise DependencyParseError(f"{path}: {type(error).__name__}") from error
    if name.endswith(".txt"):
        return _requirements(text.replace("\\\n", " ").splitlines())
    return frozenset()


def _pyproject(data: dict) -> frozenset[str]:
    project = data.get("project", {})
    lines = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        lines += group
    for group in data.get("dependency-groups", {}).values():
        lines += [item for item in group if isinstance(item, str)]

    poetry = data.get("tool", {}).get("poetry", {})
    tables = [poetry.get("dependencies", {}), poetry.get("dev-dependencies", {})]
    tables += [group.get("dependencies", {}) for group in poetry.get("group", {}).values()]
    names = {canonicalize_name(key) for table in tables for key in table}
    return _requirements(lines) | (names - {"python"})


def _package_json(data: dict) -> frozenset[str]:
    names: set[str] = set()
    for key in ("dependencies", "devDependencies"):
        names |= data.get(key, {}).keys()
    return frozenset(names)


def _conda(data: dict) -> frozenset[str]:
    names: set[str] = set()
    for item in data.get("dependencies") or []:
        if isinstance(item, dict):
            names |= _requirements(item.get("pip") or [])
        elif match := re.match(r"(?:.*::)?([\w.-]+)", item):
            names.add(canonicalize_name(match[1]))
    return frozenset(names - {"python", "pip"})


def _requirements(lines: Iterable[str]) -> frozenset[str]:
    names: set[str] = set()
    for line in lines:
        line = re.split(r"(?:^|\s)#|\s--", line, maxsplit=1)[0].strip()
        if not line or line.startswith("-"):
            continue
        try:
            names.add(canonicalize_name(Requirement(line).name))
        except InvalidRequirement:
            continue
    return frozenset(names)
