# Model

Frozen Wide ResNet 50 2 ImageNet features from layer2 and layer3 are pooled to a shared grid, concatenated, projected to 1024 channels and normalized. A seeded projected farthest-first traversal selects memory-bank entries. Exact chunked Euclidean 1-NN yields patch fields. Image score is the maximum patch distance. A disjoint subset of normal training images calibrates the 95th percentile image threshold and 99.5th percentile pixel threshold.

This is a PatchCore-inspired implementation. It omits canonical PatchCore reweighting and may differ in feature aggregation, resizing and coreset projection. It reports those facts rather than paper-equivalent results. Baselines are global feature nearest neighbour and a nearest-to-mean feature distance.
