import io
import tarfile
from urllib.error import HTTPError

import pytest

from inspection import dataset


def test_full_archive_extracts_only_requested_category(tmp_path):
    archive_buffer = io.BytesIO()
    members = {
        "mvtec_anomaly_detection/bottle/train/good/000.png": b"bottle fixture",
        "mvtec_anomaly_detection/cable/train/good/000.png": b"cable fixture",
    }
    with tarfile.open(fileobj=archive_buffer, mode="w") as tar:
        for name, content in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    archive_buffer.seek(0)
    target = tmp_path / "bottle"

    with tarfile.open(fileobj=archive_buffer, mode="r:") as tar:
        dataset._extract_category(tar, "bottle", target)

    assert (target / "train/good/000.png").read_bytes() == b"bottle fixture"
    assert (target / "train/good/000.png").read_bytes() != b"cable fixture"
    assert len(list(target.rglob("*.png"))) == 1


def test_403_prompts_for_official_category_archive(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise HTTPError(args[0], 403, "Forbidden", None, None)

    monkeypatch.setattr(dataset, "urlopen", denied)
    archive = tmp_path / "bottle.tar.xz"
    source = dataset._fetch_archive(
        "bottle",
        archive,
        upload=lambda: {"bottle.tar.xz": b"official archive fixture"},
    )

    assert archive.read_bytes() == b"official archive fixture"
    assert source == "official MVTec archive uploaded as bottle.tar.xz"


def test_403_rejects_upload_without_category_archive(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise HTTPError(args[0], 403, "Forbidden", None, None)

    monkeypatch.setattr(dataset, "urlopen", denied)

    with pytest.raises(ValueError, match="exactly one official MVTec archive"):
        dataset._fetch_archive(
            "bottle",
            tmp_path / "bottle.tar.xz",
            upload=lambda: {"notes.txt": b"not a dataset"},
        )
