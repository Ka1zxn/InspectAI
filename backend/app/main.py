"""Local review API. No model runtime or cloud credentials."""

import io
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from PIL import Image
from sqlalchemy import Float, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from inspection.common import CATEGORIES, decode
from inspection.contract import (
    LIMIT,
    Evaluation,
    Photo,
    Request,
    Results,
    check_image,
    digest,
    now,
    pack,
    png,
    uid,
    unpack,
)

BASE = Path(__file__).resolve().parents[2]
DATA = Path(os.getenv("INSPECTAI_DATA_DIR", BASE / "data" / "app"))
DATA.mkdir(parents=True, exist_ok=True)
DB = os.getenv("INSPECTAI_DATABASE", str(DATA / "inspectai.sqlite"))
MAX_IMAGE = 12 * 1024**2
engine = create_engine(
    "sqlite:///" + DB, connect_args={"check_same_thread": False} if DB.startswith("sqlite") else {}
)


class Base(DeclarativeBase):
    pass


class Inspection(Base):
    __tablename__ = "inspections"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    request: Mapped[str] = mapped_column(String)
    image_id: Mapped[str] = mapped_column(String, index=True)
    name: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(String, index=True)
    sha256: Mapped[str] = mapped_column(String, index=True)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    created: Mapped[str] = mapped_column(String, index=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    decision: Mapped[str | None] = mapped_column(String, nullable=True)
    version: Mapped[str | None] = mapped_column(String, nullable=True)
    duration: Mapped[float | None] = mapped_column(Float, nullable=True)

    def public(self):
        return {
            "id": self.id,
            "request_id": self.request,
            "image_id": self.image_id,
            "name": self.name,
            "category": self.category,
            "sha256": self.sha256,
            "width": self.width,
            "height": self.height,
            "created": self.created,
            "score": self.score,
            "threshold": self.threshold,
            "decision": self.decision,
            "version": self.version,
            "duration_ms": self.duration,
            "status": "complete" if self.score is not None else "pending",
        }


Base.metadata.create_all(engine)
app = FastAPI(title="InspectAI", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5174", "http://localhost:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def failure(code, message, status=422):
    raise HTTPException(status, detail={"code": code, "message": message})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    return {"status": "ready", "inference_provider": "colab_import"}


@app.get("/api/v1/categories")
def categories():
    return [{"id": v, "name": v.replace("_", " ").title()} for v in CATEGORIES]


@app.get("/api/v1/models")
def models():
    rows = []
    for p in (DATA / "models").glob("*/*/*/v1/model.json") if (DATA / "models").exists() else []:
        m = json.loads(p.read_text())
        m.update(
            backbone=m.get("config", {}).get("backbone", m.get("backbone")),
            smoke=m.get("config", {}).get("smoke"),
        )
        rows.append(
            {
                k: m[k]
                for k in (
                    "version",
                    "category",
                    "method",
                    "threshold",
                    "pixel_threshold",
                    "backbone",
                    "smoke",
                    "bank_rows",
                    "artifact_bytes",
                )
                if k in m
            }
        )
    return rows


@app.get("/api/v1/metrics")
def metrics():
    path = DATA / "metrics" / "evaluation.json"
    return (
        json.loads(path.read_text())
        if path.exists()
        else {"available": False, "message": "Import an evaluation package from Colab."}
    )


@app.get("/api/v1/dashboard")
def dashboard():
    with Session(engine) as s:
        rows = s.scalars(select(Inspection)).all()
    scored = [r for r in rows if r.decision]
    return {
        "total": len(rows),
        "normal": sum(r.decision == "normal" for r in scored),
        "anomalous": sum(r.decision == "anomalous" for r in scored),
        "pending": len(rows) - len(scored),
        "defect_rate": sum(r.decision == "anomalous" for r in scored) / len(scored)
        if scored
        else None,
        "recent": [r.public() for r in sorted(rows, key=lambda r: r.created, reverse=True)[:8]],
        "categories": {
            c: sum(r.category == c for r in scored)
            for c in CATEGORIES
            if any(r.category == c for r in scored)
        },
    }


@app.get("/api/v1/inspections")
def history(
    q: str = "",
    category: str | None = None,
    decision: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    request_id: str | None = None,
    offset: int = Query(0, ge=0),
):
    with Session(engine) as s:
        stmt = select(Inspection)
        if request_id:
            stmt = stmt.where(Inspection.request == request_id)
        if category:
            stmt = stmt.where(Inspection.category == category)
        if decision:
            stmt = stmt.where(Inspection.decision == decision)
        if q:
            term = q.casefold()
            stmt = stmt.where(
                Inspection.name.icontains(term, autoescape=True)
                | Inspection.id.contains(term, autoescape=True)
            )
        stmt = stmt.order_by(Inspection.created.desc(), Inspection.id).offset(offset).limit(limit)
        return [row.public() for row in s.scalars(stmt)]


@app.get("/api/v1/inspections/export")
def export(request_id: str, attachment: bool = True):
    if not re.fullmatch(r"[0-9a-f]{32}", request_id):
        failure("invalid_request", "Invalid request ID.")
    p = DATA / "requests" / (request_id + ".zip")
    if not p.is_file():
        failure("not_found", "Request does not exist.", 404)
    return Response(
        p.read_bytes(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="inspectai-request-{request_id}.zip"'
        }
        if attachment
        else {"Cache-Control": "no-store"},
    )


@app.get("/api/v1/inspections/{id}")
def detail(id: str):
    with Session(engine) as s:
        r = s.get(Inspection, id)
    if not r:
        failure("not_found", "Inspection does not exist.", 404)
    assets = {"original": f"/api/v1/inspections/{id}/assets/original"}
    assets.update(
        {
            k: f"/api/v1/inspections/{id}/assets/{k}"
            for k in ("heatmap", "overlay", "region")
            if (DATA / "assets" / (r.image_id + "_" + k + ".png")).exists()
        }
    )
    return {
        **r.public(),
        "assets": assets,
    }


@app.get("/api/v1/inspections/{id}/assets/{asset}")
def asset(id: str, asset: str):
    if asset not in ("original", "heatmap", "overlay", "region"):
        failure("not_found", "Asset missing.", 404)
    with Session(engine) as session:
        row = session.get(Inspection, id)
    if not row:
        failure("not_found", "Inspection does not exist.", 404)
    if asset == "original":
        request_path = DATA / "requests" / (row.request + ".zip")
        if not request_path.is_file():
            failure("not_found", "Original request image is missing.", 404)
        try:
            manifest, payload = unpack(request_path.read_bytes(), Request)
        except ValueError:
            failure("invalid_package", "Original request package is invalid.", 422)
        photo = next((photo for photo in manifest.images if photo.id == row.image_id), None)
        if (
            manifest.id != row.request
            or manifest.category != row.category
            or photo is None
            or photo.sha256 != row.sha256
        ):
            failure(
                "invalid_package", "Original request package does not match this inspection.", 422
            )
        image_name = row.image_id + ".png"
        if image_name not in payload:
            failure("not_found", "Original request image is missing.", 404)
        if digest(payload[image_name]) != row.sha256:
            failure("invalid_package", "Original image checksum mismatch.")
        return Response(payload[image_name], media_type="image/png")
    p = DATA / "assets" / (row.image_id + "_" + asset + ".png")
    if not p.is_file():
        failure("not_found", "Asset missing.", 404)
    return Response(p.read_bytes(), media_type="image/png")


@app.post("/api/v1/inspections")
async def create(
    category: str = Form(...),
    files: list[UploadFile] = File(...),  # noqa: B008
):
    if category not in CATEGORIES or not 1 <= len(files) <= 20:
        failure("invalid_request", "Choose a supported category and 1 to 20 images.")
    request_id = uid()
    photos = []
    payload = {}
    total_bytes = 0
    for f in files:
        raw = await f.read(MAX_IMAGE + 1)
        if len(raw) > MAX_IMAGE:
            failure("too_large", "Image exceeds 12 MiB.")
        try:
            image = decode(io.BytesIO(raw))
        except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
            failure("invalid_image", "Upload a valid PNG or JPEG under 8 megapixels.")
        iid = uid()
        blob = png(image)
        total_bytes += len(blob)
        if total_bytes > LIMIT:
            failure("too_large", "Package exceeds 96 MiB. Split into smaller batches.")
        name = Path(f.filename or "image.png").name
        if not name or len(name) > 160 or re.search(r"[\\/\x00-\x1f]", name):
            failure("invalid_name", "Use an image filename of 1 to 160 printable characters.")
        h = digest(blob)
        photos.append(
            Photo(
                id=iid,
                name=name,
                sha256=h,
                width=image.width,
                height=image.height,
            )
        )
        payload[iid + ".png"] = blob
    req = Request(
        schema_version="inspectai.request.v1",
        id=request_id,
        category=category,
        version=None,
        created=datetime.now(UTC),
        images=photos,
    )
    try:
        archive = pack(req, payload)
    except ValueError as exc:
        failure("too_large", str(exc))
    target = DATA / "requests" / (request_id + ".zip")
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_bytes(archive)
    with Session(engine) as s:
        for p in photos:
            s.add(
                Inspection(
                    id=uid(),
                    request=request_id,
                    image_id=p.id,
                    name=p.name,
                    category=category,
                    sha256=p.sha256,
                    width=p.width,
                    height=p.height,
                    created=now(),
                )
            )
        s.commit()
    return {
        "request_id": request_id,
        "count": len(photos),
        "status": "pending",
        "filename": target.name,
    }


@app.post("/api/v1/results/import")
async def import_results(file: UploadFile = File(...)):  # noqa: B008
    data = await file.read(96 * 1024**2 + 1)
    try:
        manifest, assets = unpack(data, Results)
    except ValueError as e:
        failure("invalid_package", str(e))
    with Session(engine) as s:
        rows = list(s.scalars(select(Inspection).where(Inspection.request == manifest.request_id)))
        expected = {r.image_id: r for r in rows}
        if (
            not rows
            or manifest.model.category != rows[0].category
            or {x.image_id for x in manifest.results} != set(expected)
        ):
            failure("request_mismatch", "Results do not match a local request.")
        declared = {
            result.image_id + "_" + key + ".png"
            for result in manifest.results
            for key in result.assets
        }
        if set(assets) != declared:
            failure("invalid_asset", "Package contains missing or undeclared assets.")
        for result in manifest.results:
            row = expected[result.image_id]
            if row.sha256 != result.sha256 or (
                row.version and row.version != manifest.model.version
            ):
                failure("request_mismatch", "Image or model mismatch.")
            if (result.width, result.height) != (row.width, row.height):
                failure("invalid_asset", "Result dimensions disagree with the source image.")
            for key, h in result.assets.items():
                name = result.image_id + "_" + key + ".png"
                if name not in assets or digest(assets[name]) != h:
                    failure("invalid_asset", "Asset checksum mismatch.")
                try:
                    check_image(assets[name], (row.width, row.height), h)
                except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
                    failure("invalid_asset", "Expected a valid PNG aligned to the source image.")
        if any(r.score is not None for r in rows):
            return {"imported": 0, "duplicate": True, "request_id": manifest.request_id}
        for result in manifest.results:
            row = expected[result.image_id]
            row.score = result.score
            row.threshold = manifest.model.threshold
            row.decision = result.decision
            row.version = manifest.model.version
            row.duration = result.duration_ms
            for key in result.assets:
                p = DATA / "assets" / (result.image_id + "_" + key + ".png")
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(assets[result.image_id + "_" + key + ".png"])
        s.commit()
    target = (
        DATA
        / "models"
        / manifest.model.category
        / manifest.model.method
        / manifest.model.version
        / "v1"
    )
    target.mkdir(parents=True, exist_ok=True)
    (target / "model.json").write_text(manifest.model.model_dump_json(indent=2))
    return {"imported": len(rows), "duplicate": False, "request_id": manifest.request_id}


@app.post("/api/v1/evaluations/import")
async def evaluation_import(file: UploadFile = File(...)):  # noqa: B008
    data = await file.read(2 * 1024**2 + 1)
    if len(data) > 2 * 1024**2:
        failure("too_large", "Evaluation packages must be at most 2 MiB.")
    try:
        m, a = unpack(data, Evaluation)
    except ValueError as e:
        failure("invalid_package", str(e))
    if a:
        failure("invalid_package", "Unexpected assets.")
    target = DATA / "metrics"
    target.mkdir(parents=True, exist_ok=True)
    (target / "evaluation.json").write_text(m.model_dump_json(indent=2))
    model_path = (
        DATA / "models" / m.model.category / m.model.method / m.model.version / "v1" / "model.json"
    )
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(m.model.model_dump_json(indent=2))
    return {"run_id": m.run_id, "available": True}


@app.get("/api/v1/reports/{id}")
def report(id: str):
    item = detail(id)
    if item["score"] is None:
        failure("pending", "Import this request’s Colab results first.", 409)
    return Response(
        json.dumps(item, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="inspection-{id}.json"'},
    )


@app.get("/api/v1/experiments")
def experiments():
    path = DATA / "experiments" / "experiments.json"
    return json.loads(path.read_text()) if path.exists() else []
