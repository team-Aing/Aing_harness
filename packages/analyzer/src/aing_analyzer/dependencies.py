import json
import posixpath
import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath

import yaml
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name


class DependencyParseError(ValueError):
    """The file exists but its content cannot be understood."""


@dataclass(frozen=True)
class Dependencies:
    names: frozenset[str]
    unread: int = 0  # dependency lines that could not be read
    includes: tuple[str, ...] = ()  # repository paths of `-r` files


def load_yaml(path: str, text: str) -> object:
    try:
        return yaml.safe_load(text)
    except Exception as error:  # PyYAML leaks KeyError, IndexError and others for bad tags
        # No chaining: parser errors quote the source, which may hold credentials.
        raise DependencyParseError(f"{path}: {type(error).__name__}") from None


def parse_dependencies(path: str, text: str) -> Dependencies:
    """Return declared package names. Python names are normalized."""
    name = PurePosixPath(path).name
    try:
        if name == "pyproject.toml":
            return _pyproject(path, tomllib.loads(text))
        if name == "package.json":
            return _package_json(json.loads(text))
        if name in ("environment.yml", "environment.yaml"):
            return _conda(path, load_yaml(path, text) or {})
        if name.endswith(".txt"):
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            return _requirements(path, text.replace("\\\n", " ").split("\n"))
    except DependencyParseError:
        raise
    except (ValueError, TypeError, AttributeError, RecursionError) as error:
        raise DependencyParseError(f"{path}: {type(error).__name__}") from None
    # setup.py is code, so it is only searched, never parsed or run.
    unread = int(name == "setup.py" and "install_requires" in text)
    return Dependencies(frozenset(), unread)


def _pyproject(path: str, data: dict) -> Dependencies:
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
    listed = _requirements(path, lines)
    return Dependencies(listed.names | (names - {"python"}), listed.unread, listed.includes)


def _package_json(data: dict) -> Dependencies:
    names: set[str] = set()
    for key in ("dependencies", "devDependencies"):
        names |= data.get(key, {}).keys()
    return Dependencies(frozenset(names))


def _conda(path: str, data: dict) -> Dependencies:
    names: set[str] = set()
    pip_lines: list[str] = []
    for item in data.get("dependencies") or []:
        if isinstance(item, dict):
            pip_lines += item.get("pip") or []
        elif match := re.match(r"(?:.*::)?([\w.-]+)", item):
            names.add(canonicalize_name(match[1]))
    pip = _requirements(path, pip_lines)
    return Dependencies((pip.names | names) - {"python", "pip"}, pip.unread, pip.includes)


def _requirements(path: str, lines: Iterable[str]) -> Dependencies:
    names: set[str] = set()
    includes: list[str] = []
    unread = 0
    for line in lines:
        line = re.split(r"(?:^|\s)#|\s--", line, maxsplit=1)[0].strip()
        if not line:
            continue
        if include := re.match(r"(?:-r\s*|--requirement(?:\s*=\s*|\s+))(\S+)", line):
            # A remote file is not a repository path, and its URL may hold a token.
            if "://" in include[1]:
                unread += 1
            else:
                joined = posixpath.join(posixpath.dirname(path), include[1])
                includes.append(posixpath.normpath(joined))
        elif line.startswith("-"):
            unread += line.startswith(("-e", "--editable")) and "://" in line
        else:
            try:
                names.add(canonicalize_name(Requirement(line).name))
            except (InvalidRequirement, RecursionError):
                unread += 1
    return Dependencies(frozenset(names), unread, tuple(includes))
