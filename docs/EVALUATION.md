# Evaluation

The test stage reports image AUROC, average precision, precision, recall, F1, balanced accuracy and confusion matrix. Patch maps also report pixel AUROC/AP, IoU and Dice at the normal-calibrated pixel threshold, and an exact connected-region weighted ROC integral to background FPR 0.30. Reports include score CSV, JSON-ready curves, confusion matrix and failure overlays, latency and peak allocated GPU memory.

Thresholds are fixed from held-out normal training images before test. Do not revise config after inspecting final test outcomes. Smoke outputs are not benchmark claims. Runtime and peak memory figures are Colab device-specific.
