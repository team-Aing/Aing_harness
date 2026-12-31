import pytest
from aing_analyzer.models import FileEntry, Snapshot


@pytest.fixture
def make_snapshot():
    def make(files: dict[str, str], truncated: bool = False) -> Snapshot:
        entries = tuple(FileEntry(path, len(text.encode())) for path, text in files.items())
        return Snapshot("0" * 40, entries, truncated, files)

    return make
