"""Local-only API tests use generated fixture pixels, never MVTec or model inference."""

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app import main as api
from inspection.contract import Evaluation, Model, Result, Results, digest, pack, png, uid


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.sqlite'}", connect_args={"check_same_thread": False}
    )
    api.Base.metadata.create_all(engine)
    monkeypatch.setattr(api, "engine", engine)
    monkeypatch.setattr(api, "DATA", tmp_path / "data")
    api.DATA.mkdir()
    with TestClient(api.app) as test:
        yield test
    engine.dispose()


def image_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (48, 48), (20, 80, 120)).save(buf, "PNG")
    return buf.getvalue()


def test_health_and_categories(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").status_code == 200
    assert len(client.get("/api/v1/categories").json()) == 15


def create_request(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/inspections",
        data={"category": "bottle"},
        files=[("files", ("fixture.png", image_bytes(), "image/png"))],
    )
    assert response.status_code == 200
    return response.json()


def test_request_create_export_and_history(client: TestClient):
    created = create_request(client)
    exported = client.get(
        "/api/v1/inspections/export", params={"request_id": created["request_id"]}
    )
    assert exported.status_code == 200
    assert exported.content.startswith(b"PK")
    history = client.get("/api/v1/inspections")
    assert len(history.json()) == 1
    assert history.json()[0]["status"] == "pending"
    detail = client.get(f"/api/v1/inspections/{history.json()[0]['id']}").json()
    original = client.get(detail["assets"]["original"])
    assert original.status_code == 200
    assert original.headers["content-type"] == "image/png"
    assert original.content == image_bytes()


def test_rejects_invalid_image_without_database_write(client: TestClient):
    response = client.post(
        "/api/v1/inspections",
        data={"category": "bottle"},
        files=[("files", ("bad.png", b"not an image", "image/png"))],
    )
    assert response.status_code == 422
    with Session(api.engine) as session:
        assert session.query(api.Inspection).count() == 0


def test_rejects_oversized_image(client: TestClient):
    response = client.post(
        "/api/v1/inspections",
        data={"category": "bottle"},
        files=[("files", ("large.png", b"x" * (api.MAX_IMAGE + 1), "image/png"))],
    )
    assert response.status_code == 422
    with Session(api.engine) as session:
        assert session.query(api.Inspection).count() == 0


def model_fixture() -> Model:
    return Model(
        version="a" * 16 + "-v1",
        category="bottle",
        method="patchcore",
        config={
            "category": "bottle",
            "method": "patchcore",
            "smoke": True,
            "backbone": "wide_resnet50_2",
        },
        threshold=0.7,
        pixel_threshold=0.8,
        bank_rows=2,
        bank_dim=4,
        artifact_bytes=128,
        fit_seconds=2.0,
        fit_peak_mb=100.0,
        dataset="b" * 64,
        train_sha256="c" * 64,
        cal_sha256="d" * 64,
        train_count=8,
        cal_count=2,
        versions={"torch": "fixture"},
        weights="fixture-only",
        transform="fixture",
        pipeline="v1",
        extract_seconds=1.0,
        bank_seconds=0.5,
        bank_sha256="e" * 64,
    )


def result_package(request_id: str, photo: dict) -> bytes:
    asset = png(Image.new("RGB", (photo["width"], photo["height"]), (240, 20, 30)))
    result = Result(
        inspection_id=uid(),
        image_id=photo["id"],
        sha256=photo["sha256"],
        score=0.3,
        decision="normal",
        duration_ms=1.2,
        timestamp=datetime.now(UTC),
        width=photo["width"],
        height=photo["height"],
        assets={"heatmap": digest(asset), "overlay": digest(asset)},
    )
    manifest = Results(
        schema_version="inspectai.results.v1",
        request_id=request_id,
        model=model_fixture(),
        results=[result],
    )
    return pack(
        manifest, {photo["id"] + "_heatmap.png": asset, photo["id"] + "_overlay.png": asset}
    )


def test_result_import_detail_report_and_deduplication(client: TestClient):
    created = create_request(client)
    request_path = api.DATA / "requests" / (created["request_id"] + ".zip")
    from inspection.contract import Request

    manifest, _assets = __import__("inspection.contract", fromlist=["unpack"]).unpack(
        request_path.read_bytes(), Request
    )
    package = result_package(created["request_id"], manifest.images[0].model_dump())
    imported = client.post(
        "/api/v1/results/import", files={"file": ("result.zip", package, "application/zip")}
    )
    assert imported.status_code == 200
    assert imported.json()["imported"] == 1
    duplicate = client.post(
        "/api/v1/results/import", files={"file": ("result.zip", package, "application/zip")}
    )
    assert duplicate.json()["duplicate"] is True
    item = client.get("/api/v1/inspections").json()[0]
    detail = client.get(f"/api/v1/inspections/{item['id']}")
    assert detail.json()["decision"] == "normal"
    assert "original" in detail.json()["assets"]
    assert client.get(detail.json()["assets"]["original"]).status_code == 200
    assert "heatmap" in detail.json()["assets"]
    assert client.get(detail.json()["assets"]["heatmap"]).status_code == 200
    assert client.get(f"/api/v1/reports/{item['id']}").status_code == 200


def test_rejects_malformed_package_without_partial_database_write(client: TestClient):
    create_request(client)
    response = client.post(
        "/api/v1/results/import", files={"file": ("bad.zip", b"broken", "application/zip")}
    )
    assert response.status_code == 422
    with Session(api.engine) as session:
        rows = session.query(api.Inspection).all()
        assert len(rows) == 1
        assert rows[0].score is None


def test_rejects_extra_result_asset(client: TestClient):
    created = create_request(client)
    request_path = api.DATA / "requests" / (created["request_id"] + ".zip")
    from inspection.contract import Request, unpack

    request, _assets = unpack(request_path.read_bytes(), Request)
    good = png(Image.new("RGB", (48, 48), "red"))
    result = Result(
        inspection_id=uid(),
        image_id=request.images[0].id,
        sha256=request.images[0].sha256,
        score=0.3,
        decision="normal",
        duration_ms=1.0,
        timestamp=datetime.now(UTC),
        width=48,
        height=48,
        assets={"heatmap": digest(good)},
    )
    manifest = Results(
        schema_version="inspectai.results.v1",
        request_id=created["request_id"],
        model=model_fixture(),
        results=[result],
    )
    package = pack(manifest, {result.image_id + "_heatmap.png": good, "extra.png": good})
    response = client.post(
        "/api/v1/results/import", files={"file": ("extra.zip", package, "application/zip")}
    )
    assert response.status_code == 422
    with Session(api.engine) as session:
        row = session.query(api.Inspection).one()
        assert row.score is None


def test_evaluation_import_updates_metrics_and_model_registry(client: TestClient):
    evaluation = Evaluation(
        schema_version="inspectai.evaluation.v1",
        run_id=uid(),
        model=model_fixture(),
        metrics={
            "auroc": 0.5,
            "average_precision": 0.5,
            "precision": 0.5,
            "recall": 0.5,
            "f1": 0.5,
            "balanced_accuracy": 0.5,
            "pixel_auroc": 0.5,
            "pixel_ap": 0.5,
            "iou": 0.5,
            "dice": 0.5,
            "aupro_30": 0.5,
        },
        confusion=[[1, 0], [0, 1]],
        roc=[[0.0, 0.0], [1.0, 1.0]],
        pr=[[0.0, 1.0], [1.0, 0.0]],
        examples=[],
    )
    package = pack(evaluation, {})
    response = client.post(
        "/api/v1/evaluations/import",
        files={"file": ("evaluation.zip", package, "application/zip")},
    )
    assert response.status_code == 200
    assert client.get("/api/v1/metrics").json()["model"]["version"] == evaluation.model.version
    assert client.get("/api/v1/models").json()[0]["category"] == "bottle"


def test_request_lookup_and_corrupt_original(client: TestClient):
    from inspection.contract import Request, unpack

    first = create_request(client)
    create_request(client)
    response = client.get(
        "/api/v1/inspections", params={"request_id": first["request_id"], "limit": 1}
    )
    row = response.json()[0]
    assert row["request_id"] == first["request_id"]
    path = api.DATA / "requests" / (first["request_id"] + ".zip")
    req, images = unpack(path.read_bytes(), Request)
    images[row["image_id"] + ".png"] = png(Image.new("RGB", (48, 48), "green"))
    path.write_bytes(pack(req, images))
    assert client.get(f"/api/v1/inspections/{row['id']}/assets/original").status_code == 422
    invalid = client.get("/api/v1/inspections/export", params={"request_id": "../invalid"})
    assert invalid.status_code == 422


def test_bad_result_pixels_and_dimensions_are_rejected(client: TestClient):
    from inspection.contract import Request, unpack

    request_id = create_request(client)["request_id"]
    path = api.DATA / "requests" / (request_id + ".zip")
    request, _ = unpack(path.read_bytes(), Request)
    package = result_package(request_id, request.images[0].model_dump())
    manifest, assets = unpack(package, Results)
    row = manifest.results[0]
    for width, pixel in [(50, image_bytes()), (48, b"bad png")]:
        row.width = width
        row.assets["heatmap"] = digest(pixel)
        assets[row.image_id + "_heatmap.png"] = pixel
        res = client.post(
            "/api/v1/results/import", files={"file": ("bad.zip", pack(manifest, assets))}
        )
        assert res.status_code == 422
        assert res.json()["detail"]["code"] == "invalid_asset"
        assert client.get("/api/v1/dashboard").json()["pending"] == 1


def test_invalid_upload_name_and_oversized_evaluation(client):
    response = client.post(
        "/api/v1/inspections",
        data={"category": "bottle"},
        files={"files": ("a" * 161 + ".png", image_bytes(), "image/png")},
    )
    assert response.status_code == 422
    response = client.post(
        "/api/v1/evaluations/import", files={"file": ("oversized.zip", b"x" * (2 * 1024**2 + 1))}
    )
    assert response.status_code == 422
