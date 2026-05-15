from datetime import UTC, datetime

import pytest
from PIL import Image

from inspection.contract import Photo, Request, digest, pack, png, read_request, uid


def test_request_roundtrip():
    image = Image.new("RGB", (48, 40), (4, 5, 6))
    blob = png(image)
    iid = uid()
    manifest = Request(
        schema_version="inspectai.request.v1",
        id=uid(),
        category="bottle",
        version=None,
        created=datetime.now(UTC),
        images=[Photo(id=iid, name="fixture.png", sha256=digest(blob), width=48, height=40)],
    )
    request, assets = read_request(pack(manifest, {iid + ".png": blob}))
    assert request.id == manifest.id
    assert assets[iid + ".png"] == blob


def test_rejects_mismatch():
    image = Image.new("RGB", (48, 40))
    blob = png(image)
    iid = uid()
    manifest = Request(
        schema_version="inspectai.request.v1",
        id=uid(),
        category="bottle",
        version=None,
        created=datetime.now(UTC),
        images=[Photo(id=iid, name="x.png", sha256="0" * 64, width=48, height=40)],
    )
    with pytest.raises(ValueError):
        read_request(pack(manifest, {iid + ".png": blob}))
