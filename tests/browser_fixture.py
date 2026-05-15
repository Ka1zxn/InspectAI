"""Build explicitly synthetic ZIPs from a browser download. No model runtime."""

import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / "src")]
out = Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True, parents=True)
os.environ["INSPECTAI_DATA_DIR"] = str(out)
os.environ["INSPECTAI_DATABASE"] = str(out / "fixture.sqlite")

from test_api import image_bytes, model_fixture, result_package

from inspection.contract import Evaluation, Results, pack, read_request, uid, unpack

if len(sys.argv) == 2:
    (out / "sample.png").write_bytes(image_bytes())
else:
    request, _ = read_request(Path(sys.argv[2]).read_bytes())
    rows, assets = [], {}
    for i, photo in enumerate(request.images):
        package = result_package(request.id, photo.model_dump())
        single, images = unpack(package, Results)
        row = single.results[0]
        if i == 0:
            row.score, row.decision = 0.9, "anomalous"
        rows.append(row)
        assets.update(images)
    batch = Results(
        schema_version="inspectai.results.v1",
        request_id=request.id,
        model=model_fixture(),
        results=rows,
    )
    (out / "result.zip").write_bytes(pack(batch, assets))
    evaluation = Evaluation(
        schema_version="inspectai.evaluation.v1",
        run_id=uid(),
        model=model_fixture(),
        metrics=dict.fromkeys(
            [
                "auroc",
                "average_precision",
                "precision",
                "recall",
                "f1",
                "balanced_accuracy",
                "pixel_auroc",
                "pixel_ap",
                "iou",
                "dice",
                "aupro_30",
            ],
            0.5,
        ),
        confusion=[[1, 1], [1, 1]],
        roc=[[0.0, 0.0], [1.0, 1.0]],
        pr=[[0.0, 1.0], [1.0, 0.0]],
        examples=[],
    )
    (out / "evaluation.zip").write_bytes(pack(evaluation, {}))
