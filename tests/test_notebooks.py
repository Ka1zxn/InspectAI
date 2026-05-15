"""Notebook structure and regular Python cell syntax checks."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks" / "colab"
EXPECTED = [
    "00_InspectAI_Complete_Pipeline.ipynb",
    "01_Environment_Setup.ipynb",
    "02_Dataset_Exploration.ipynb",
    "03_Image_Preprocessing.ipynb",
    "04_Feature_Extraction.ipynb",
    "05_Baseline_Models.ipynb",
    "06_PatchCore_Fitting.ipynb",
    "07_Model_Evaluation.ipynb",
    "08_Anomaly_Visualization.ipynb",
    "09_Model_Comparison.ipynb",
    "10_Cloud_Inference.ipynb",
    "11_Batch_Inspection.ipynb",
    "12_Experiment_Tracking.ipynb",
]


def test_all_requested_notebooks_exist_and_parse():
    assert sorted(path.name for path in NOTEBOOKS.glob("*.ipynb")) == sorted(EXPECTED)
    for name in EXPECTED:
        notebook = json.loads((NOTEBOOKS / name).read_text(encoding="utf-8-sig"))
        assert notebook["nbformat"] == 4
        assert notebook["cells"]
        for cell in notebook["cells"]:
            if cell["cell_type"] != "code":
                continue
            source = "".join(cell["source"])
            python_source = "\n".join(
                line for line in source.splitlines() if not line.lstrip().startswith("!")
            )
            if python_source.strip():
                compile(python_source, name, "exec")


def test_pipeline_has_gpu_drive_fit_eval_and_inference_stages():
    notebook = json.loads((NOTEBOOKS / EXPECTED[0]).read_text(encoding="utf-8-sig"))
    source = "\n".join("".join(cell.get("source", [])) for cell in notebook["cells"])
    for marker in (
        "torch.cuda.is_available",
        "drive.mount",
        "fit(CONFIG",
        "evaluate(MODEL",
        "inspect(data",
    ):
        assert marker in source


def test_request_cells_forward_the_selected_model():
    from types import SimpleNamespace

    primary = ROOT / EXPECTED[0]
    assert primary.read_bytes() == (NOTEBOOKS / EXPECTED[0]).read_bytes()
    for index in (0, 10, 11):
        book = json.loads((NOTEBOOKS / EXPECTED[index]).read_text(encoding="utf-8-sig"))
        code = ["".join(c["source"]) for c in book["cells"] if c["cell_type"] == "code"]
        if index:
            assert any("BytesIO(uploaded[source_name])" in cell for cell in code)
        request = next(cell for cell in code if "inspect(data" in cell)
        calls = []

        def fake_inspect(data, drive, work, version, calls=calls):
            calls.append((data, version))
            return "results.zip"

        state = {
            "files": SimpleNamespace(
                upload=lambda: {"inspectai-request-1 (2).zip": b"test"}, download=lambda name: None
            ),
            "DRIVE": None,
            "WORK": None,
            "META": {"version": "a" * 16 + "-v1"},
            "inspect": fake_inspect,
        }
        exec(request.replace("from inspection.inference import inspect", ""), state)  # noqa: S102
        assert calls == [(b"test", None if index else state["META"]["version"])]
