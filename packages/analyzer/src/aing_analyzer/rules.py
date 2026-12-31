"""Tables that map packages and files to findings."""

import re
import tomllib
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from .dependencies import DependencyParseError, load_yaml
from .units import is_python_marker

STACKS = frozenset(
    {
        "python",
        "fastapi",
        "pytorch",
        "ultralytics",
        "transformers",
        "peft",
        "embeddings",
        "vector-db",
        "llm-api",
        "typescript",
        "react",
        "nextjs",
        "nestjs",
        "java",
        "kotlin",
        "spring",
        "rust",
        "opencv",
        "mediapipe",
        "database",
    }
)
TOOLS = frozenset(
    {
        "ruff",
        "eslint",
        "oxlint",
        "prettier",
        "jest",
        "gradle",
        "ktlint",
        "spotless",
        "github-actions",
    }
)
SIGNALS = frozenset({"training_code", "dataset_config", "model_serving", "notebooks"})

WEB_FRAMEWORKS = frozenset({"fastapi", "flask", "litestar"})
INFERENCE_LIBRARIES = frozenset({"torch", "onnxruntime", "transformers", "ultralytics", "vllm"})

_PACKAGES = {
    "fastapi": ("fastapi",),
    "pytorch": ("torch", "pytorch"),
    "ultralytics": ("ultralytics",),
    "transformers": ("transformers",),
    "peft": ("peft",),
    "embeddings": ("sentence-transformers", "fastembed"),
    "vector-db": (
        "chromadb",
        "faiss-cpu",
        "faiss-gpu",
        "qdrant-client",
        "pinecone",
        "weaviate-client",
        "pgvector",
        "pymilvus",
    ),
    "llm-api": (
        "openai",
        "anthropic",
        "google-genai",
        "google-generativeai",
        "ollama",
        "litellm",
        "@anthropic-ai/sdk",
    ),
    "opencv": (
        "opencv-python",
        "opencv-python-headless",
        "opencv-contrib-python",
        "opencv-contrib-python-headless",
    ),
    "mediapipe": ("mediapipe",),
    "database": (
        "sqlalchemy",
        "sqlmodel",
        "alembic",
        "django",
        "prisma",
        "@prisma/client",
        "typeorm",
        "drizzle-orm",
        "sequelize",
        "knex",
    ),
    "typescript": ("typescript",),
    "react": ("react",),
    "nextjs": ("next",),
    "nestjs": ("@nestjs/core",),
    "eslint": ("eslint",),
    "oxlint": ("oxlint",),
    "prettier": ("prettier",),
    "jest": ("jest",),
}
_FINDING_BY_PACKAGE = {name: finding for finding, names in _PACKAGES.items() for name in names}
_LLM_PREFIXES = ("langchain", "@ai-sdk/")
_WORKFLOW = re.compile(r"\.github/workflows/[^/]+\.ya?ml")

_FILE_PATTERNS = {
    "tsconfig.json": "typescript",
    "Cargo.toml": "rust",
    "ruff.toml": "ruff",
    ".ruff.toml": "ruff",
    "eslint.config.*": "eslint",
    ".eslintrc*": "eslint",
    ".oxlintrc.json": "oxlint",
    ".prettierrc*": "prettier",
    "prettier.config.*": "prettier",
    "jest.config.*": "jest",
    "*.ipynb": "notebooks",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
}
_BUILD_PATTERNS = {
    "spring": r"org\.springframework|libs\.plugins\.spring",
    "kotlin": r"kotlin\(\s*\"|org\.jetbrains\.kotlin|libs\.plugins\.kotlin|kotlin-maven-plugin",
    "ktlint": r"ktlint",
    "spotless": r"spotless",
}
_GRADLE_JAVA = r"""(?m)['"]java(?:-library)?['"]|^[ \t]*`?java(?:-library)?`?[ \t\r]*$"""
# Strings are matched so that comment markers inside them are skipped. The closing quote is
# optional so that an unclosed string is not rescanned from every later quote.
_GRADLE_TOKEN = re.compile(r"""'(?:\\.|[^'\\\n])*'?|"(?:\\.|[^"\\\n])*"?|/\*|//""")
_XML_TOKEN = re.compile("<!--")
_COMMENT_END = {"<!--": "-->", "/*": "*/", "//": "\n"}


def findings_for_package(name: str) -> frozenset[str]:
    if name.startswith(_LLM_PREFIXES):
        return frozenset({"llm-api"})
    if name.startswith("@mediapipe/"):
        return frozenset({"mediapipe"})
    finding = _FINDING_BY_PACKAGE.get(name)
    return frozenset({finding}) if finding else frozenset()


def findings_for_file(path: str, text: str | None) -> frozenset[str]:
    """Return findings from a file's name and, when given, its content."""
    name = PurePosixPath(path).name
    found = {finding for pattern, finding in _FILE_PATTERNS.items() if fnmatchcase(name, pattern)}
    if is_python_marker(path):
        found.add("python")
    # GitHub only runs the workflows at the repository root.
    if _WORKFLOW.fullmatch(path):
        found.add("github-actions")
    if text is None:
        return frozenset(found)

    if name == "pyproject.toml":
        try:
            tool = tomllib.loads(text).get("tool")
        except (ValueError, RecursionError) as error:
            raise DependencyParseError(f"{path}: {type(error).__name__}") from error
        if isinstance(tool, dict) and "ruff" in tool:
            found.add("ruff")
    if name.endswith((".yaml", ".yml")) and _is_dataset(load_yaml(path, text)):
        found.add("dataset_config")
    if name == "pom.xml" or name.startswith("build.gradle"):
        found |= _build_findings(name, text)
    return frozenset(found)


def _is_dataset(data: object) -> bool:
    return isinstance(data, dict) and {"train", "val", "names"} <= data.keys()


def _strip_comments(text: str, token: re.Pattern[str]) -> str:
    """Drop comments in one pass. An unclosed comment drops the rest of the text."""
    parts = []
    kept = position = 0
    while match := token.search(text, position):
        closer = _COMMENT_END.get(match[0])
        if closer is None:
            position = match.end()
            continue
        parts.append(text[kept : match.start()])
        end = text.find(closer, match.end())
        if end == -1:
            kept = len(text)
            break
        # The newline that ends a line comment stays in the code.
        kept = position = end if closer == "\n" else end + len(closer)
    parts.append(text[kept:])
    return " ".join(parts)


def _build_findings(name: str, text: str) -> set[str]:
    code = _strip_comments(text, _XML_TOKEN if name == "pom.xml" else _GRADLE_TOKEN)
    found = {finding for finding, pattern in _BUILD_PATTERNS.items() if re.search(pattern, code)}
    is_java = "kotlin" not in found if name == "pom.xml" else re.search(_GRADLE_JAVA, code)
    if is_java:
        found.add("java")
    return found
