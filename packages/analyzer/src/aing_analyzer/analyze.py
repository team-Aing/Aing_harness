from collections.abc import Iterable, Sequence
from pathlib import PurePosixPath

from packaging.utils import canonicalize_name

from .code_signals import SourceParseError, read_code
from .dependencies import DependencyParseError, parse_dependencies
from .models import Analysis, Evidence, FileEntry, Snapshot, Unit
from .rules import (
    INFERENCE_LIBRARIES,
    SIGNALS,
    STACKS,
    TOOLS,
    WEB_FRAMEWORKS,
    findings_for_file,
    findings_for_package,
)
from .units import SOURCE_SUFFIXES, assign_files, is_marker, is_repository_path

MAX_SOURCE_FILES_PER_UNIT = 40
MAX_YAML_FILES_PER_UNIT = 40
MAX_FILE_BYTES = 1_048_576

_CONFIG_DIRECTORIES = frozenset({"config", "configs", "data"})
_TEST_DIRECTORIES = frozenset({"test", "tests"})
_TRAINING_NAMES = ("train", "finetune", "fit")
_IMPORT_ALIASES = {"faiss": "faiss-cpu", "cv2": "opencv-python"}


def select_files(files: Sequence[FileEntry]) -> tuple[str, ...]:
    """Name the files whose contents `analyze` needs."""
    return _select(files)[0]


def analyze(snapshot: Snapshot) -> Analysis:
    selected, warnings = _select(snapshot.files)
    if snapshot.truncated:
        warnings.append("The file list is incomplete. A missing finding does not mean absence.")
    for path in selected:
        if path not in snapshot.contents:
            warnings.append(f"{path}: content is not available")

    contents = {path: snapshot.contents[path] for path in selected if path in snapshot.contents}
    units = tuple(
        _analyze_unit(unit, files, contents, warnings)
        for unit, files in assign_files(file.path for file in snapshot.files).items()
    )
    return Analysis(snapshot.commit, snapshot.truncated, units, tuple(sorted(warnings)))


def _select(files: Sequence[FileEntry]) -> tuple[tuple[str, ...], list[str]]:
    sizes = {file.path: file.size for file in files}
    selected: list[str] = []
    warnings = [
        f"{path!r}: skipped because the path is invalid"
        for path in sizes
        if not is_repository_path(path)
    ]

    def readable(paths: Iterable[str]) -> list[str]:
        kept = []
        for path in paths:
            if sizes[path] > MAX_FILE_BYTES:
                warnings.append(f"{path}: skipped because it is larger than {MAX_FILE_BYTES} bytes")
            else:
                kept.append(path)
        return kept

    for unit, paths in assign_files(sizes).items():
        selected += readable(path for path in paths if is_marker(path))
        for label, candidates, limit in (
            ("source", filter(_is_source, paths), MAX_SOURCE_FILES_PER_UNIT),
            ("YAML", filter(_may_be_dataset, paths), MAX_YAML_FILES_PER_UNIT),
        ):
            ordered = sorted(readable(candidates), key=_reading_order)
            selected += ordered[:limit]
            if len(ordered) > limit:
                warnings.append(f"{unit}: read {limit} of {len(ordered)} {label} files")
    return tuple(sorted(selected)), warnings


def _analyze_unit(
    unit: str, files: tuple[str, ...], contents: dict[str, str], warnings: list[str]
) -> Unit:
    strong: set[tuple[str, str]] = set()
    weak: set[tuple[str, str]] = set()
    declared: dict[str, str] = {}

    for path in files:
        text = contents.get(path)
        strong |= {(finding, path) for finding in findings_for_file(path, None)}
        if text is None:
            continue
        try:
            if _is_source(path):
                facts = read_code(path, text)
                weak |= {(finding, path) for finding in _import_findings(facts.imports)}
                if facts.has_training:
                    strong.add(("training_code", path))
                if facts.skipped_cells:
                    warnings.append(f"{path}: {facts.skipped_cells} code cells could not be read")
            else:
                strong |= {(finding, path) for finding in findings_for_file(path, text)}
                dependencies = parse_dependencies(path, text)
                for package in dependencies.names:
                    declared.setdefault(package, path)
                    strong |= {(finding, path) for finding in findings_for_package(package)}
                if dependencies.unread:
                    warnings.append(
                        f"{path}: {dependencies.unread} dependency entries were not read"
                    )
                for include in dependencies.includes:
                    if include not in contents:
                        warnings.append(f"{path}: included file {include} was not read")
        except (DependencyParseError, SourceParseError) as error:
            warnings.append(f"Could not read {error}")

    inference = sorted(INFERENCE_LIBRARIES & declared.keys())
    if inference and WEB_FRAMEWORKS & declared.keys():
        strong.add(("model_serving", declared[inference[0]]))
    if source := next(filter(_is_source, files), None):
        weak.add(("python", source))

    confirmed = {finding for finding, _ in strong}
    weak = {(finding, path) for finding, path in weak if finding not in confirmed}
    found = confirmed | {finding for finding, _ in weak}
    evidence = [Evidence(finding, path, "strong") for finding, path in strong]
    evidence += [Evidence(finding, path, "weak") for finding, path in weak]
    return Unit(
        path=unit,
        stacks=tuple(sorted(found & STACKS)),
        tools=tuple(sorted(found & TOOLS)),
        signals=tuple(sorted(found & SIGNALS)),
        evidence=tuple(sorted(evidence, key=lambda item: (item.finding, item.file))),
    )


def _import_findings(imports: Iterable[str]) -> set[str]:
    names = (_IMPORT_ALIASES.get(name, canonicalize_name(name)) for name in imports)
    return {finding for name in names for finding in findings_for_package(name)}


def _is_source(path: str) -> bool:
    directories = PurePosixPath(path).parts[:-1]
    return (
        path.endswith(SOURCE_SUFFIXES)
        and not is_marker(path)
        and not _TEST_DIRECTORIES.intersection(directories)
    )


def _may_be_dataset(path: str) -> bool:
    file = PurePosixPath(path)
    return (
        file.suffix in (".yaml", ".yml")
        and not is_marker(path)
        and ("data" in file.name or file.parent.name in _CONFIG_DIRECTORIES)
    )


def _reading_order(path: str) -> tuple[bool, int, str]:
    is_training = any(word in PurePosixPath(path).name.lower() for word in _TRAINING_NAMES)
    return not is_training, path.count("/"), path
