# Recorded Colab Bottle evaluation

Verified source: the downloaded and validated full-run package evaluation-487218b9475041c6-v1.zip. It records smoke false. Its version and metrics were imported through the local FastAPI endpoint.

- Image confusion matrix [[20, 0], [0, 63]] across 83 test images.
- Image AUROC 1.000, precision 1.000, recall 1.000, F1 1.000.
- Pixel AUROC 0.9841 and pixel AP 0.7261.
- Mask IoU 0.2789 and Dice 0.4362. Image classification was perfect in this run. Defect region overlap was incomplete.
- Recorded score time 1.468 s. The package also records 17.69 ms per image and 56.54 images per second. Both values are retained without asserting their timing scopes.

These are measurements in this package. The official test set is report-only. The exported browser graph was subsequently checked against the recorded version and graph checksum. Browser performance on other images remains unverified.
