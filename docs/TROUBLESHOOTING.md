# Troubleshooting

- GPU assertion: select Runtime → Change runtime type → GPU, reconnect, rerun.
- Torch/torchvision mismatch: use a fresh current Colab runtime and its matched torch wheel. Avoid installing a CPU replacement.
- Drive mount errors: complete Google authentication in the official Colab UI.
- Interrupted download: rerun acquisition. Verify archive checksum before trusting a cached copy.
- Dataset HTTP 403: MVTec refused the direct archive request. Complete the download form on MVTec's official AD page, obtain the requested category archive, and select the full dataset archive or category archive (`.tar.xz` or `.txz`) in Colab when prompted. The notebook extracts only the configured category. Do not use a mirror.
- Missing model artifact: run the fit cell with matching category, method and config. Inference requires a PatchCore artifact.
- Version mismatch: load artifact with the recorded torch, torchvision and Pillow versions.
- ZIP validation error: re-export from the app and upload the untouched ZIP.
- Local API port busy: inspect the listener before starting another process. Do not stop unrelated applications.
