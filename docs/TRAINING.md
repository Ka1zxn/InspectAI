# Training

All computation runs in Colab. Select a GPU and authenticate Drive manually. The source ZIP installs the reusable package around the Colab-provided torch/torchvision pair. Wide ResNet 50 2 weights are pretrained ImageNet weights. Its backbone stays frozen. The fitted anomaly model is a normal-only memory bank plus calibration thresholds.

The deterministic category train normals are split into memory-bank fitting and held-out normal calibration. Official test images are used only in the final report. Restarting with the same source/config/dataset fingerprints reuses Drive feature and bank checkpoints. Smoke mode uses a tiny subset and is a pipeline check, not benchmark evidence.

The current implementation is PatchCore-inspired. It uses a shared grid, channel-wise adaptive average pooling, a seeded 64-dimensional projection for farthest-first coreset traversal, exact chunked Euclidean k-nearest distances and max patch image scoring. It does not implement canonical PatchCore reweighting and is not paper-equivalent.
