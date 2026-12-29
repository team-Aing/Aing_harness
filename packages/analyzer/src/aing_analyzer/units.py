from collections.abc import Iterable
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

ROOT = "."
IGNORED_DIRECTORIES = frozenset(
    {
        "node_modules",
        ".venv",
        "venv",
        "site-packages",
        "__pycache__",
        "dist",
        "build",
        "target",
        ".next",
        "vendor",
        "third_party",
    }
)
PYTHON_MARKERS = (
    "pyproject.toml",
    "requirements*.txt",
    "setup.py",
    "environment.yml",
    "environment.yaml",
)
OTHER_MARKERS = ("package.json", "Cargo.toml", "build.gradle", "build.gradle.kts", "pom.xml")
SOURCE_SUFFIXES = (".py", ".ipynb")


def is_ignored(path: str) -> bool:
    return any(part in IGNORED_DIRECTORIES for part in PurePosixPath(path).parts[:-1])


def is_python_marker(path: str) -> bool:
    return _matches(path, PYTHON_MARKERS)


def is_marker(path: str) -> bool:
    return _matches(path, PYTHON_MARKERS + OTHER_MARKERS)


def assign_files(paths: Iterable[str]) -> dict[str, tuple[str, ...]]:
    """Map each unit path to its files. Every file belongs to its nearest enclosing unit."""
    kept = sorted(path for path in paths if not is_ignored(path))
    markers = [path for path in kept if is_marker(path)]
    declared = {ROOT} | {str(PurePosixPath(path).parent) for path in markers}
    root_has_python = any(is_python_marker(path) and "/" not in path for path in markers)

    units: dict[str, list[str]] = {unit: [] for unit in declared}
    for path in kept:
        unit = next(str(p) for p in PurePosixPath(path).parents if str(p) in declared)
        if unit == ROOT and "/" in path and path.endswith(SOURCE_SUFFIXES) and not root_has_python:
            unit = path.split("/", 1)[0]
        units.setdefault(unit, []).append(path)
    return {unit: tuple(files) for unit, files in sorted(units.items())}


def _matches(path: str, patterns: tuple[str, ...]) -> bool:
    name = PurePosixPath(path).name
    return any(fnmatchcase(name, pattern) for pattern in patterns)
