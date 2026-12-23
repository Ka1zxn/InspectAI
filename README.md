# InspectAI

InspectAI prepares inspection requests locally, scores them in Google Colab and displays the returned evidence. A pending inspection has no decision. The API runs without PyTorch. The local test suite uses generated images and fixture ZIPs. A separate bottle run was reported by the user in Colab.

## Bottle inspection preview

![InspectAI offline browser demo showing a detected bottle anomaly and the saved Colab evaluation](docs/screenshots/bottle-inspection.png)

The browser scores the image locally and displays the saved evaluation from the Bottle Colab run. Image from [MVTec AD](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) by Bergmann, Fauser, Sattlegger and Steger, © 2019 MVTec Software GmbH, licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). See the [model and image notice](frontend/public/trained-model/NOTICE.md) and [evaluation report](docs/BOTTLE_COLAB_RUN.md).

## Languages and technologies

| Area | Technologies |
|---|---|
| Languages | Python, TypeScript, JavaScript, HTML, CSS, PowerShell |
| Machine learning | PyTorch and TorchVision in Colab, ONNX Runtime Web for local inference |
| Backend | FastAPI, Pydantic, SQLAlchemy, SQLite |
| Frontend | React, Vite, Lucide |
| Testing and delivery | pytest, Playwright, Ruff, ESLint, Docker Compose, GitHub Actions |

## Install and check

Use Python 3.12 with uv and Node 22.13+ or a compatible newer Node release. From InspectAI in PowerShell run the following commands.

    uv sync --locked --python 3.12
    npm.cmd ci --prefix frontend
    ./scripts/test.ps1 -Browser

The browser test starts its own API and Vite on the project ports and uses isolated test data. Run it with those ports free. It uses installed Microsoft Edge on Windows or Playwright Chromium elsewhere. If needed, run `npx playwright install chromium` from frontend. The script stops on a failed check.

## Start locally

In two PowerShell terminals from this directory:

    ./scripts/start.ps1 api
    ./scripts/start.ps1 web

API docs: http://127.0.0.1:8002/docs  
UI: http://127.0.0.1:5174  
Readiness: http://127.0.0.1:8002/ready

Select image/category, create request, export its ZIP, run Colab inference and import the result ZIP. Dashboard totals include pending images. Only imported results contribute normal and anomaly decisions. See [Colab steps](COLAB_QUICKSTART.md) for the two different ZIP imports.

MVTec AD has 15 categories and masks. Its CC BY-NC-SA 4.0 licence prohibits commercial use. Review the [official terms](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) before use. Dataset acquisition is notebook-only.

The browser app runs the exported Bottle PatchCore model on the local CPU without internet or an AI provider. Start both documented services and visit http://127.0.0.1:5174/trained-model/InspectAI.html. Chromium blocks ONNX worker imports from file:// pages, so serve the included HTML and model from localhost. Select one of the four included Bottle examples or upload an aligned top-down Bottle photo.

The browser model under frontend/public/trained-model matches the full Colab evaluation in docs/BOTTLE_COLAB_RUN.md. Model provenance and terms are in frontend/public/trained-model/NOTICE.md. The four MVTec AD images are in frontend/public/trained-model/demo-images with attribution and the CC BY-NC-SA 4.0 license. Retain attribution and noncommercial use. The API button explains that no hosted service is connected. Colab ZIP remains available for manual inference.

Export_Bottle_Offline.ipynb documents deriving the browser model. The provided export was checked against the Colab version and ONNX graph hash, then successfully run offline in the browser.
The PatchCore-inspired implementation uses frozen ImageNet ResNet features, per-stage multiscale maps, a seeded projected farthest-first coreset and exact chunked 1-NN scoring. It is inspired by PatchCore and does not reproduce every paper component. A global feature k-NN control and a centroid distance control provide baselines. The recorded Bottle evaluation is in docs/BOTTLE_COLAB_RUN.md.

## Verify the offline model

From the project root run python scripts/verify_offline_model.py. The graph is included in browser script segments. Review the model notice and upstream terms before use or redistribution.
