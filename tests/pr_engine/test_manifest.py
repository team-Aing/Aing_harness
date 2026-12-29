import json

import pytest
from aing_pr_engine.manifest import InstalledItem, Manifest, read_manifest, write_manifest
from aing_pr_engine.models import PlanError

VALID = {
    "schema": 1,
    "catalog_version": "1.0.0",
    "platforms": ["claude"],
    "auto_update": True,
    "shared_files": {},
    "kept_files": [],
    "items": [{"id": "a", "version": "1.0.0", "units": [], "files": {"p": "sha"}}],
}


def test_round_trip():
    manifest = read_manifest(b"\xef\xbb\xbf" + json.dumps(VALID).encode())

    assert manifest.items == (InstalledItem("a", "1.0.0", (), {"p": "sha"}),)
    assert read_manifest(write_manifest(manifest)) == manifest
    assert json.loads(write_manifest(manifest)) == VALID


def test_items_and_paths_are_sorted():
    items = (
        InstalledItem("b", "1", (), {}),
        InstalledItem("a", "1", (), {"z": "1", "y": "2"}),
    )
    data = json.loads(write_manifest(Manifest("1", ("claude",), False, {}, ("d", "c"), items)))

    assert [item["id"] for item in data["items"]] == ["a", "b"]
    assert list(data["items"][0]["files"]) == ["y", "z"]
    assert data["kept_files"] == ["c", "d"]


@pytest.mark.parametrize(
    "content",
    [
        b"{secret",
        b"\xff",
        b"[]",
        *(
            json.dumps(VALID | change).encode()
            for change in (
                {"schema": 2},
                {"schema": True},
                {"catalog_version": 1},
                {"platforms": ["vim"]},
                {"auto_update": "no"},
                {"shared_files": []},
                {"kept_files": [1]},
                {"items": {}},
                {"items": [{"id": "a"}]},
                {"items": VALID["items"] * 2},
                {"kept_files": ["\ud800"]},
            )
        ),
    ],
)
def test_invalid_manifest(content):
    with pytest.raises(PlanError) as error:
        read_manifest(content)

    assert error.value.code == "invalid_manifest"
    assert "secret" not in str(error.value)
