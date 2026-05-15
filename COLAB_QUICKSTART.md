# InspectAI in Colab

## Inspect a new image with an existing model

1. Start the local app as described in [README](README.md). In Inspect, choose the category that matches your saved model. For the existing run choose Bottle. Use a comparable top-down view of the bottle opening. Upload PNG or JPEG files and click **Create request**, then **Export request ZIP**.
2. Open `notebooks/colab/10_Cloud_Inference.ipynb` from the current project in a fresh Colab GPU runtime. Use the same Drive account as the saved checkpoint. Choose **Run all** and authorize Drive when prompted.
3. When asked for the project, select the current `InspectAI_Colab_Source.zip`. At the request prompt choose the downloaded `inspectai-request-…zip`. Notebook 11 also accepts multiple request packages. Each request can have up to 20 images. Each ZIP must fit within 96 MiB. Split large batches if the generated result exceeds the limit.
4. A single full checkpoint for the category is selected automatically. If prompted, set `MODEL_VERSION` to one of the listed versions including the `-v1` suffix in quotes. Run the request cell and download cell again. Smoke models require explicit selection. The loader checks the bank checksum and runtime versions. Reuse the original runtime versions if a mismatch is reported.
5. In Inspect choose **Import Colab result ZIP** and select `results-…zip`. Open the image selector for a batch or return via History. Original, heatmap, overlay and region views depend on the assets in the package. An anomaly means the score exceeded a threshold calibrated on normal images. The model cannot identify the specific cause of damage.

The saved checkpoint lives in `MyDrive/InspectAI/models/<category>/patchcore/<run>/v1/` with model.json and bank.pt. Results are also copied to `MyDrive/InspectAI/exports/<category>/patchcore/<version>/`. Inference uses that saved bank, so there is no need to download the dataset or fit again.

## Fit and evaluate a new category

Use the current `00_InspectAI_Complete_Pipeline.ipynb` and source ZIP together. Select a GPU before starting. Sections 1–4 check resources, configure the run, mount Drive and load the project. Section 5 acquires the configured category. If the official server refuses direct access, upload the category archive obtained through [MVTec AD](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) under its terms. Keep data out of source control.

Section 6 fits and calibrates on separate normal training partitions. Section 7 measures the official test split for reporting. Smoke mode checks execution on a small subset. Set `SMOKE=False` in section 2 for a full category run and rerun the subsequent stages. Keep test outcomes out of parameter and threshold choices.

For evaluation, download `MyDrive/InspectAI/exports/evaluation-<version>.zip` and select **Evaluation → Import evaluation ZIP**. This populates metrics and model metadata. It cannot complete a pending inspection. Section 8 is optional and runs inference with the current model on a request exported from the app.
