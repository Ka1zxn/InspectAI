"""Notebook-only provider. Load artifacts without touching the dataset."""

import io
from datetime import UTC, datetime
from time import perf_counter

import torch
from tqdm.auto import tqdm

from .artifacts import select_version
from .common import decode, publish
from .contract import Result, Results, digest, pack, png, read_request, uid
from .data import transform
from .model import Config, score
from .training import load
from .visualization import render


@torch.inference_mode()
def inspect(data, drive, work, version):
    req, images = read_request(data)
    version = select_version(drive, req, version)
    print("Using", req.category, "PatchCore", version)
    folder = drive / "models" / req.category / "patchcore" / version[:-3] / "v1"
    net, bank, model = load(folder, work)
    if (
        model["version"] != version
        or model["category"] != req.category
        or model["method"] != "patchcore"
    ):
        raise ValueError("Request and artifact mismatch")
    c = Config(**model["config"])
    prepare = transform(c.size)
    outputs = []
    assets = {}
    for photo in tqdm(req.images, desc="Inspecting"):
        start = perf_counter()
        image = decode(io.BytesIO(images[photo.id + ".png"]))
        scores, maps = score(net, prepare(image)[None], bank, c)
        raw = float(scores[0])
        rendered = render(image, maps[0].cpu().numpy(), model["pixel_threshold"])
        files = {k: png(v) for k, v in rendered.items()}
        for kind, blob in files.items():
            assets[photo.id + "_" + kind + ".png"] = blob
        outputs.append(
            Result(
                inspection_id=uid(),
                image_id=photo.id,
                sha256=photo.sha256,
                score=raw,
                decision="anomalous" if raw > model["threshold"] else "normal",
                duration_ms=1000 * (perf_counter() - start),
                timestamp=datetime.now(UTC),
                width=image.width,
                height=image.height,
                assets={k: digest(v) for k, v in files.items()},
            )
        )
    manifest = Results(
        schema_version="inspectai.results.v1", request_id=req.id, model=model, results=outputs
    )
    output = work / ("results-" + req.id + ".zip")
    output.write_bytes(pack(manifest, assets))
    for dest in ("inspections", "exports"):
        publish(output, drive / dest / req.category / "patchcore" / version / output.name)
    return output
