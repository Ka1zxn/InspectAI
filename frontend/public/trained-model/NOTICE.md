# Model provenance and terms

The browser model is the Bottle export of InspectAI version 487218b9475041c6-v1. Its reconstructed ONNX SHA-256 is 7cb8f01344fd6c549869ca023d68193f53ba5f23da26746648923aa55de3c59e. The graph contains a Wide ResNet 50-2 ImageNet pretrained feature extractor and the fitted Bottle anomaly reference representation.

MVTec AD is by Paul Bergmann, Michael Fauser, David Sattlegger and Carsten Steger, MVTec Software GmbH. The dataset is offered under CC BY-NC-SA 4.0. See https://www.mvtec.com/research-teaching/datasets/mvtec-ad and https://creativecommons.org/licenses/by-nc-sa/4.0/. Four unchanged Bottle test images are included in demo-images. Their attribution and license are in that directory. Use the dataset and any applicable derived material under its noncommercial terms.

The feature extractor uses TorchVision IMAGENET1K_V1 weights. TorchVision notes that pretrained weights may have their own or dataset-derived terms. Review https://docs.pytorch.org/vision/stable/models.html and the ImageNet terms before redistribution or use. The included TorchVision and ONNX Runtime notices apply to their respective software.

The graph is stored as base64 segments in bank-000.js through bank-048.js. Run python scripts/verify_offline_model.py from the project root to verify the reconstructed graph.
