# Artifacts and Drive

The Colab setup creates `MyDrive/InspectAI/{project,datasets,checkpoints,models,experiments,metrics,inspections,exports,reports,logs}`. Category, method, fingerprint/run and version partition model artifacts. Feature and bank tensors are hashed and Drive-backed. Model JSON records config, category, train/calibration digests, runtime versions, threshold, bank checksum/shape/bytes and runtime.

The local app imports metadata and actual result images only. It does not need the model memory bank. Dataset archives and trained banks remain in Drive.
