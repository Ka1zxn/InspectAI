# InspectAI handover

The repository includes the Bottle browser model under frontend/public/trained-model. Run python scripts/verify_offline_model.py to check its reconstructed ONNX hash.

Install the dependencies as shown in README.md and start the web service. Open http://127.0.0.1:5174/trained-model/InspectAI.html and select an aligned Bottle image. Inference runs in the browser on the local CPU. The API and Colab workflows can also be started as documented in the README.

The published snapshot includes four MVTec Bottle examples with attribution and license in frontend/public/trained-model/demo-images. Local inspection records remain excluded. Model provenance, upstream terms and software notices are in frontend/public/trained-model/NOTICE.md.

Earlier local browser checks used the original MVTec examples. The repository browser test checks the bundled examples and synthetic uploads. Hosted checks run on each push.
