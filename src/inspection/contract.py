"""Portable v1 exchange. ZIP entries are read by exact name, never extracted."""

import io
import re
import zipfile
import zlib
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from .common import CATEGORIES, decode

LIMIT = 96 * 1024**2
ID = Annotated[str, Field(pattern="^[0-9a-f]{32}$")]
Hash = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
Version = Annotated[str, Field(pattern="^[0-9a-f]{16}-v1$")]
Score = Annotated[float, Field(ge=0, le=1e12)]
Unit = Annotated[float, Field(ge=0, le=1)]


def uid():
    return uuid4().hex


def now():
    return datetime.now(UTC).isoformat()


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class Photo(Schema):
    id: ID
    name: str = Field(min_length=1, max_length=160, pattern=r"^[^/\\\x00-\x1f]+$")
    sha256: Hash
    width: int = Field(ge=32, le=250000)
    height: int = Field(ge=32, le=250000)


class Request(Schema):
    schema_version: Literal["inspectai.request.v1"]
    id: ID
    category: str
    version: Version | None
    created: AwareDatetime
    images: list[Photo] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def valid(self):
        if self.category not in CATEGORIES or len({x.id for x in self.images}) != len(self.images):
            raise ValueError("Invalid request")
        return self


class Model(Schema):
    version: Version
    category: str
    method: Literal["patchcore", "global", "centroid"]
    config: dict[str, str | int | float | bool | list[str]]
    threshold: Score
    pixel_threshold: Score | None
    bank_rows: int = Field(gt=0)
    bank_dim: int = Field(gt=0)
    artifact_bytes: int = Field(gt=0)
    fit_seconds: Score
    fit_peak_mb: Score
    dataset: Hash
    train_sha256: Hash
    cal_sha256: Hash
    train_count: int = Field(gt=0)
    cal_count: int = Field(gt=0)
    versions: dict[str, str]
    weights: str
    transform: str
    pipeline: Literal["v1"]
    extract_seconds: Score
    bank_seconds: Score
    bank_sha256: Hash

    @model_validator(mode="after")
    def valid(self):
        c = self.config
        if (
            self.category not in CATEGORIES
            or c.get("category") != self.category
            or c.get("method") != self.method
            or not isinstance(c.get("smoke"), bool)
            or not isinstance(c.get("backbone"), str)
            or (self.method == "patchcore") != (self.pixel_threshold is not None)
        ):
            raise ValueError("Inconsistent model")
        return self


class Result(Schema):
    inspection_id: ID
    image_id: ID
    sha256: Hash
    score: Score
    decision: Literal["normal", "anomalous"]
    duration_ms: Score
    timestamp: AwareDatetime
    width: int = Field(ge=32, le=250000)
    height: int = Field(ge=32, le=250000)
    assets: dict[str, Hash]

    @model_validator(mode="after")
    def valid(self):
        if not set(self.assets) <= {"heatmap", "overlay", "region"}:
            raise ValueError("Unsupported result asset")
        return self


class Results(Schema):
    schema_version: Literal["inspectai.results.v1"]
    request_id: ID
    model: Model
    results: list[Result] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def valid(self):
        ids = [item.image_id for item in self.results]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate image result")
        if any(
            item.decision != ("anomalous" if item.score > self.model.threshold else "normal")
            for item in self.results
        ):
            raise ValueError("Decision disagrees with score and model threshold")
        return self


class Evaluation(Schema):
    schema_version: Literal["inspectai.evaluation.v1"]
    run_id: ID
    model: Model
    metrics: dict[str, Score]
    confusion: list[list[Annotated[int, Field(ge=0)]]]
    roc: list[list[Unit]] = Field(min_length=2, max_length=5000)
    pr: list[list[Unit]] = Field(min_length=2, max_length=5000)
    examples: list[Literal["TP", "TN", "FP", "FN"]] = Field(max_length=4)

    @model_validator(mode="after")
    def valid(self):
        required = {"auroc", "average_precision", "precision", "recall", "f1", "balanced_accuracy"}
        if self.model.method == "patchcore":
            required.update(["pixel_auroc", "pixel_ap", "iou", "dice", "aupro_30"])
        if (
            not required <= self.metrics.keys()
            or any(self.metrics[k] > 1 for k in required)
            or len(self.confusion) != 2
            or any(len(row) != 2 for row in self.confusion + self.roc + self.pr)
            or len(set(self.examples)) != len(self.examples)
        ):
            raise ValueError("Invalid metrics or curves")
        return self


def png(image):
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def digest(data):
    return sha256(data).hexdigest()


def pack(manifest, assets):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as z:
        z.writestr("manifest.json", manifest.model_dump_json())
        for name, content in assets.items():
            z.writestr(name, content)
    if buf.tell() > LIMIT:
        raise ValueError("Package exceeds 96 MiB. Split into smaller batches.")
    return buf.getvalue()


def unpack(data, kind):
    if len(data) > LIMIT:
        raise ValueError("Package exceeds 96 MiB")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            items = z.infolist()
            names = z.namelist()
            if (
                len(items) > 61
                or len(set(names)) != len(items)
                or sum(i.file_size for i in items) > LIMIT
            ):
                raise ValueError("Duplicate entries or excessive size")
            for item in items:
                if (
                    item.compress_type != 0
                    or item.flag_bits & 1
                    or item.file_size != item.compress_size
                    or item.filename != item.orig_filename
                    or not re.fullmatch(r"manifest\.json|[a-zA-Z0-9_-]+\.png", item.filename)
                ):
                    raise ValueError("Invalid ZIP entry")
            if z.getinfo("manifest.json").file_size > 1_000_000:
                raise ValueError("Manifest too large")
            obj = kind.model_validate_json(z.read("manifest.json"))
            assets = {n: z.read(n) for n in names if n != "manifest.json"}
            return obj, assets
    except (
        KeyError,
        OSError,
        RuntimeError,
        ValidationError,
        zipfile.BadZipFile,
        EOFError,
        zlib.error,
        NotImplementedError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ValueError("Invalid inspection archive") from exc


def check_image(data, size=None, expected=None):
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or (expected and digest(data) != expected):
        raise ValueError("PNG checksum mismatch")
    image = decode(io.BytesIO(data))
    if size and image.size != size:
        raise ValueError("Image alignment mismatch")
    return image


def read_request(data):
    req, assets = unpack(data, Request)
    if set(assets) != {p.id + ".png" for p in req.images}:
        raise ValueError("Request files mismatch")
    for p in req.images:
        check_image(assets[p.id + ".png"], (p.width, p.height), p.sha256)
    return req, assets
