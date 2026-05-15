"""Exercise version selection with metadata only. No tensors are loaded."""

import json
from types import SimpleNamespace

import pytest

from inspection.artifacts import select_version


def test_version_resolution(tmp_path):
    request = SimpleNamespace(category="bottle", version=None)

    def checkpoint(key, smoke):
        folder = tmp_path / "models" / "bottle" / "patchcore" / key / "v1"
        folder.mkdir(parents=True)
        meta = {
            "category": "bottle",
            "method": "patchcore",
            "version": key + "-v1",
            "config": {"smoke": smoke},
        }
        (folder / "model.json").write_text(json.dumps(meta))
        (folder / "bank.pt").touch()
        return meta["version"]

    with pytest.raises(ValueError, match="No complete"):
        select_version(tmp_path, request)
    smoke = checkpoint("a" * 16, True)
    with pytest.raises(ValueError, match="MODEL_VERSION"):
        select_version(tmp_path, request)
    full = checkpoint("b" * 16, False)
    assert select_version(tmp_path, request) == full
    assert select_version(tmp_path, request, smoke) == smoke
    other = checkpoint("c" * 16, False)
    with pytest.raises(ValueError, match="MODEL_VERSION"):
        select_version(tmp_path, request)
    request.version = other
    assert select_version(tmp_path, request, full) == other
    request.category = "grid"
    with pytest.raises(ValueError, match="Missing model"):
        select_version(tmp_path, request)
