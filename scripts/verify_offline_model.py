"""Verify the bundled browser model without loading the graph into memory."""
import base64
import hashlib
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "frontend/public/trained-model"
expected = "7cb8f01344fd6c549869ca023d68193f53ba5f23da26746648923aa55de3c59e"
digest = hashlib.sha256()
size = 0
for index in range(49):
    text = (root / f"bank-{index:03}.js").read_text(encoding="utf-8").strip()
    match = re.fullmatch(r"window[.]graphParts[.]push[(]'([A-Za-z0-9+/=]+)'[)];?", text)
    if not match:
        raise SystemExit(f"Invalid model segment {index}")
    chunk = base64.b64decode(match.group(1), validate=True)
    digest.update(chunk)
    size += len(chunk)
if size != 153527384 or digest.hexdigest() != expected:
    raise SystemExit(f"Model verification failed: {size} bytes, {digest.hexdigest()}")
print(f"Verified {size} bytes, SHA-256 {digest.hexdigest()}")
