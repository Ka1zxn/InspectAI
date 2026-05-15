"""Select a saved category bank without importing a GPU runtime."""

import json
import re


def select_version(drive, request, version=None):
    root = drive / "models" / request.category / "patchcore"
    selected = request.version or version
    if selected:
        if not re.fullmatch(r"[0-9a-f]{16}-v1", selected):
            raise ValueError("Expected a 16-digit hexadecimal run ID followed by -v1.")
        folder = root / selected[:-3] / "v1"
        if not all((folder / name).is_file() for name in ("model.json", "bank.pt")):
            raise ValueError(f"Missing model or bank in {folder}. Check category and version.")
        return selected

    full, smoke = [], []
    for path in sorted(root.glob("*/v1/model.json")):
        run = path.parents[1].name
        if not re.fullmatch(r"[0-9a-f]{16}", run) or not path.with_name("bank.pt").is_file():
            continue
        meta = json.loads(path.read_text(encoding="utf-8"))
        if (
            meta.get("version") != run + "-v1"
            or meta.get("category") != request.category
            or meta.get("method") != "patchcore"
        ):
            continue
        mode = meta.get("config", {}).get("smoke")
        if isinstance(mode, bool):
            (smoke if mode else full).append(meta["version"])
    if len(full) == 1:
        return full[0]
    if not full and not smoke:
        raise ValueError(f"No complete checkpoint in {root}. Fit this category in notebook 00.")
    raise ValueError(
        f"Set MODEL_VERSION explicitly for {request.category} and rerun the request cell. "
        f"Full versions {full}. Smoke versions {smoke}."
    )
