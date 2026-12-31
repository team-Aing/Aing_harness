"""Build a snapshot from the committed objects of a local Git clone."""

import os
import subprocess
from pathlib import Path

from .analyze import select_files
from .models import FileEntry, Snapshot

_REGULAR_FILE_MODES = (b"100644", b"100755")
# These override `-C`, and Git hooks set them.
_REPOSITORY_VARIABLES = frozenset(
    {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
    }
)


class GitSourceError(RuntimeError):
    """The snapshot cannot be read from this clone."""


def load_snapshot(repo: Path, ref: str = "HEAD") -> Snapshot:
    resolved = _git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
    commit = resolved.decode().strip()

    files: list[FileEntry] = []
    blobs: dict[str, bytes] = {}
    for record in _git(repo, "ls-tree", "-r", "-z", "--long", "--full-tree", commit).split(b"\0"):
        if not record:
            continue
        details, raw_path = record.split(b"\t", 1)
        mode, _, blob, size = details.split()
        if mode in _REGULAR_FILE_MODES:
            path = raw_path.decode("utf-8", "replace")
            files.append(FileEntry(path, int(size)))
            blobs[path] = blob

    selected = select_files(files)
    texts = _read_blobs(repo, [blobs[path] for path in selected])
    contents = {path: text for path, text in zip(selected, texts, strict=True) if text is not None}
    return Snapshot(commit, tuple(files), truncated=False, contents=contents)


def _read_blobs(repo: Path, blobs: list[bytes]) -> list[str | None]:
    """Read blobs in order. A blob that is not UTF-8 text becomes None."""
    output = _git(repo, "cat-file", "--batch", stdin=b"".join(blob + b"\n" for blob in blobs))
    texts: list[str | None] = []
    position = 0
    for blob in blobs:
        header_end = output.index(b"\n", position)
        header = output[position:header_end].split()
        if len(header) != 3:
            raise GitSourceError(f"object {blob.decode()} is missing from this clone")
        start = header_end + 1
        end = start + int(header[2])
        try:
            texts.append(output[start:end].decode("utf-8-sig"))
        except UnicodeDecodeError:
            texts.append(None)
        position = end + 1
    return texts


def _git(repo: Path, *args: str, stdin: bytes = b"") -> bytes:
    # A partial clone must not fetch missing objects from the network.
    env = {name: value for name, value in os.environ.items() if name not in _REPOSITORY_VARIABLES}
    env |= {"GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args], input=stdin, capture_output=True, env=env
        )
    except OSError as error:
        raise GitSourceError(f"cannot run git: {error}") from error
    if result.returncode:
        message = result.stderr.decode("utf-8", "replace").strip() or "git failed"
        raise GitSourceError(message.splitlines()[0])
    return result.stdout
