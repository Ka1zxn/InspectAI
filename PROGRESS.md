# InspectAI · active completion checkpoint

Expanded package/API coverage to 9 tests, then added two notebook structure and cell-compile checks. Latest pytest run passed 11. Ruff passed for selected API, common/contract and test files. Python compile and strict TypeScript/Vite production build passed. Added a primary Colab notebook and stage-focused notebooks, Dockerfile, Compose, CI and technical docs. ZIP regenerated/integrity tested. Compose YAML parses without running Docker.

Corrected the API start script's environment path. It starts Uvicorn successfully on 127.0.0.1:8002, but an external PowerShell loopback request timed out in this environment. Frontend request previously returned HTTP 200 on 5174, then its process was stopped. Browser automation remains unavailable.

Colab is not executed. No dataset/model/evaluation outputs exist. Notebook source cells compile, but no Colab runtime validation has happened. Browser workflow and CI/container execution remain pending.

## Colab source archive fix (2026-12-23)

Inspected the live Colab traceback through the connected browser session. The actual failure was `ERROR: Could not open requirements file`: the previously generated ZIP flattened directory paths, so `requirements/colab.txt` and `src/inspection/*` were absent at the extracted locations. This was a project packaging bug, not a GPU, sign-in, or pip dependency conflict.

Added `scripts/build-colab-source.ps1` to preserve project-relative paths and verify the required Colab files. Regenerated `InspectAI_Colab_Source.zip`; ZIP integrity and extraction checks passed, with `requirements/colab.txt` and `src/inspection/training.py` present. SHA-256: `E65B0F1342EC124EDFC1503852BD9ACECA98E02C526973996A2691E45F1D2424`. Updated primary notebook copies to reject malformed archives before extraction and print pip output on installation failures. The live Colab session still has the old archive extracted, so GPU training/evaluation remain unverified pending replacement with the regenerated ZIP.

## Colab duplicate-upload filename fix (2026-12-23)

The current Colab upload cell rejected `InspectAI_Colab_Source (3).zip` because Colab auto-renamed duplicate uploads, while the notebook required the exact unsuffixed name. Updated the primary and standalone notebook upload matchers to accept Colab suffixes, rebuilt and integrity-checked the source ZIP. SHA-256: `6B3E6954CBB855F6D8F5A1199D8AEF6E8C306C0CC336BB0BC343F286B0CEC9BE`. The already-open Google Drive notebook still contains its older strict matcher; Colab execution remains pending.

## Self-contained Colab bootstrap fix (2026-12-23)

The user-visible `NameError: WORK is not defined` confirmed that the saved primary pipeline bootstrap cell omitted the Drive mount and `DRIVE`/`WORK` initialization. Added Drive mount, workspace setup, required folders, and source archive upload/extraction to that same cell in both primary notebook copies. Verified JSON and Python syntax for all cells in both copies, automatic Colab upload suffix handling, ZIP integrity, and required archive paths. Colab runtime execution is still pending.

## Official MVTec HTTP 403 fallback (2026-12-23)

The Colab stack trace showed `HTTP Error 403` from the direct MVTec category archive request. Added a fallback that prompts for one `.tar.xz`/`.txz` category archive obtained through MVTec’s official AD download form, then continues existing checksum, tar path validation, image/mask validation and Drive caching. Added two focused tests for the 403 upload and invalid upload cases. `pytest -q`: 13 passed; Ruff passed on the changed downloader/tests. Notebook JSON/code parse and rebuilt source ZIP integrity/required paths passed. Actual official archive acquisition, GPU fit and test evaluation remain pending.

## Colab dataset acquisition and reporting fix (2026-12-23)

The user uploaded the official bottle category archive (155,880,244 bytes). Colab acquired it and validated all 63 masks; the cell then failed only at `json.dumps` because the notebook had not imported `json`. Added the import to both primary notebook copies. Updated dataset handling to support full or category `.tar.xz` archives and extract only the configured category. Local verification: `pytest -q` 14 passed; Ruff passed on changed dataset/test files; primary notebook code parsed; source ZIP integrity passed. GPU fitting/evaluation remain pending.

## Colab training and evaluation checkpoint (2026-12-23)

The live Colab screenshot shows T4 model fitting completed and saved its checkpoint to Drive. Smoke evaluation scored one batch (`Official test 1/1`) then failed at `json.dumps` because `json` was not imported. Added `import json` to every affected saved notebook cell (primary and stage notebooks), rebuilt source ZIP. `pytest -q`: 14 passed; Ruff passed for changed dataset/test files; notebook syntax check passed after filtering Colab shell magics; ZIP integrity passed. The current live evaluation cell must be rerun after `import json` to complete metric display/export; no retraining is needed.

## Inspection UI and local API checkpoint (2026-12-23)

Updated the existing React workspace with an original dark inspection console influenced by the public visual references: multi-image upload queue, category selector, result evidence tabs, calibrated score/threshold panel, Colab ZIP handoff, request history, evaluation import and model registry. Pro-only source was not extracted. Added a validated original-image asset route sourced from the local request ZIP; result and evaluation imports expose their model metadata in the registry. Inspection summary cards now use API dashboard totals.

Verification: `pytest -q` passed 15 tests, selected Ruff checks passed, Python compile passed, and `npm run build` passed strict TypeScript and Vite production build. A local Vite request returned HTTP 200. The API process started, but PowerShell readiness requests timed out. Full browser interaction remains unverified: the CUA connector returned a transport error, Playwright's bundled browser was not installed, and an Edge attempt did not finish. The Vite dev process later exited with Node out-of-memory. ESLint could not run because ESLint is not installed. No UI browser test is claimed.

## InspectAI local browser verification

The normal start commands served a ready API on 127.0.0.1 port 8002 and Vite on 5174. The web page and proxied dashboard, models and metrics routes returned HTTP 200. The in-app download requests a ZIP without the attachment header, checks the response and saves it as a browser download. Direct API downloads still default to attachments.

The full local check `./scripts/test.ps1 -Browser` passed with 20 pytest tests and 2 Playwright tests in Edge. Ruff, ESLint, strict TypeScript, Vite production build, Python compilation and uv lock verification passed. Playwright starts both servers using separate test storage with the project ports free. The test exported an actual two-image request, used it to build a synthetic result, opened a second request, and imported the first result. It checked matching, both decisions, original/heatmap/overlay, duplicate handling, history after reload, JSON report download, evaluation import, model registry, and mobile validation. Fixture values have no model performance meaning.

The user supplied Colab screenshots of Bottle fitting and evaluation, including an 11/11 batch progress indicator and a saved evaluation ZIP. No real result or evaluation ZIP was found in the project for local verification. The signed-in Colab session could not be reached because Windows denied the automation connector access. No local model execution occurred.

For a fresh GPU session use the current notebooks/colab/10_Cloud_Inference.ipynb with InspectAI_Colab_Source.zip and an exported request. The single and batch notebooks select an unambiguous full checkpoint or ask for an explicit version. Section 8 of notebook 00 uses the current model version. The source archive passed CRC and byte comparisons for all 47 entries, including 13 stage notebooks. SHA-256 dd767e43e7797b8dd1c3848809be6e37589081bba4ec2ea805ee79d49949244c.

The revised GPU inference path, an actual returned result and evaluation import, other categories, CI execution and Docker execution remain unverified. See InspectAI/COLAB_QUICKSTART.md in the workspace for the handoff.


## Offline portfolio demo checkpoint

Validated and imported the user's downloaded full Bottle evaluation ZIP locally through FastAPI. See docs/BOTTLE_COLAB_RUN.md for measured results.

Created frontend/public/demo.html and four official MVTec Bottle test images under frontend/public/demo-images with license and attribution. The offline page runs a normal image-reference baseline that explicitly differs from Wide ResNet PatchCore. The React app API choice opens an unavailable-host message. Colab ZIP remains the request path.

Export_Bottle_Offline.ipynb restores the saved full Drive bank, checks version and bank hash, converts the Wide ResNet feature pipeline to ONNX, and packages the graph for browser inference. This export has not run. No trained ONNX bundle exists yet. The model is in Google Drive. Do not claim its browser inference is ready.

The report import passed. The headless browser regression suite was rerun after adding all four sample images. Hosted inference, Docker, and hosted CI remain unverified.


Final verification completed. 21 pytest, Ruff, ESLint, Vite and TypeScript build, and all 3 isolated headless Brave tests passed. The final Brave test opened the standalone file offline and accepted an included broken Bottle image. Both startup commands now run. Readiness and imported metrics returned successfully. Export notebook syntax checked. The trained ONNX export and browser model inference still require a Colab GPU run.

## Trained Bottle model bundle verified

Received InspectAI-Offline.zip from the user. Verified ZIP CRC, safe paths, 62 files, 153,527,384-byte ONNX graph, SHA-256 7cb8f01344fd6c549869ca023d68193f53ba5f23da26746648923aa55de3c59e, and model version 487218b9475041c6-v1 matching the imported Colab evaluation metadata. Installed bundle in frontend/public/trained-model. Added official ORT worker files and local wasm paths to resolve the worker origin error.

Final regression passed 20 pytest, Ruff, ESLint, strict TypeScript, Vite production build, and 3 headless Brave tests. The last test blocked non-loopback requests and ran actual PatchCore inference on the included real MVTec broken_large Bottle image. The browser resize initially produced a false positive on the included good sample. Switched canvas downsampling to high quality and verified both good.png as Within normal range and broken_large.png as Anomaly detected in the final 1.2-minute headless Brave run. The main app and local API serve the model bundle. Direct file:// opening is blocked for ONNX WASM worker imports by Chromium origin policy.

The user bundle contains four real MVTec images and the original license. Attribution is stored beside them. Retain noncommercial terms. No Docker, hosted CI, paid cloud API, or desktop Colab use is claimed.
