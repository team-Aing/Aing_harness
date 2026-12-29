"""Read facts from Python source without executing it."""

import ast
import json
import warnings
from collections.abc import Iterator
from dataclasses import dataclass

_TRAINER_LIBRARIES = frozenset({"transformers", "trl", "lightning", "pytorch_lightning"})
_PYTHON_CELL_MAGICS = ("%%time", "%%capture")


class SourceParseError(ValueError):
    """The source file cannot be parsed."""


@dataclass(frozen=True)
class CodeFacts:
    imports: frozenset[str]
    has_training: bool
    skipped_cells: int = 0


def read_code(path: str, text: str) -> CodeFacts:
    try:
        tree, skipped = _parse_notebook(text) if path.endswith(".ipynb") else (_parse(text), 0)
        nodes = list(ast.walk(tree))
        imported = list(_import_origins(nodes))
        imports = frozenset(origin.split(".")[0] for _, origin in imported)
        return CodeFacts(imports, _has_training(nodes, dict(imported), imports), skipped)
    except (SyntaxError, ValueError, TypeError, AttributeError) as error:
        raise SourceParseError(f"{path}: {type(error).__name__}") from error
    except (RecursionError, MemoryError) as error:
        raise SourceParseError(f"{path}: too complex to parse") from error


def _parse(text: str) -> ast.Module:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ast.parse(text)


def _parse_notebook(text: str) -> tuple[ast.Module, int]:
    """Merge every readable code cell, because cells share one namespace.

    Also return the number of cells that could not be parsed.
    """
    body: list[ast.stmt] = []
    failures: list[SyntaxError] = []
    parsed = 0
    for cell in json.loads(text).get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        code = "".join(cell.get("source", ""))
        if code.startswith("%%") and not code.startswith(_PYTHON_CELL_MAGICS):
            continue
        lines = []
        for line in code.splitlines():
            statement = line.lstrip()
            if statement.startswith(("%", "!")):
                # `pass` keeps a block valid when the magic was its only statement.
                line = line[: -len(statement)] + "pass"
            lines.append(line)
        try:
            body += _parse("\n".join(lines)).body
        except SyntaxError as error:
            failures.append(error)
        else:
            parsed += bool(code.strip())
    if failures and not parsed:
        raise failures[-1]
    return ast.Module(body=body, type_ignores=[]), len(failures)


def _import_origins(nodes: list[ast.AST]) -> Iterator[tuple[str, str]]:
    """Yield each local name with the dotted path it was imported from."""
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                yield (alias.asname, alias.name) if alias.asname else (top, top)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                yield alias.asname or alias.name, f"{node.module}.{alias.name}"


def _has_training(nodes: list[ast.AST], origins: dict[str, str], imports: frozenset[str]) -> bool:
    def built_kind(call: ast.AST) -> str | None:
        """Return `YOLO` or `Trainer` when this call builds such an object."""
        if not isinstance(call, ast.Call) or not (name := _dotted(call.func)):
            return None
        head, _, rest = name.partition(".")
        origin = f"{origins.get(head, '')}.{rest}".strip(".")
        library, class_name = origin.split(".")[0], origin.split(".")[-1]
        if library == "ultralytics" and class_name == "YOLO":
            return "YOLO"
        if library in _TRAINER_LIBRARIES and class_name.endswith("Trainer"):
            return "Trainer"
        return None

    builders = {
        _dotted(target): kind
        for node in nodes
        if isinstance(node, ast.Assign) and (kind := built_kind(node.value))
        for target in node.targets
        if _dotted(target)
    }
    for node in nodes:
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        method, owner = node.func.attr, node.func.value
        name = _dotted(owner)
        if "torch" in imports:
            if method == "backward":
                return True
            if method == "step" and "optim" in name.lower():
                return True
        kind = built_kind(owner) or builders.get(name)
        if method == "train" and kind or method == "fit" and kind == "Trainer":
            return True
    return False


def _dotted(node: ast.AST) -> str:
    """Return `a.b.c` for a plain name or attribute chain, otherwise an empty string."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    return ".".join(reversed([*parts, node.id]))
