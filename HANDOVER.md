# InspectAI handover

The repository includes the Bottle browser model under frontend/public/trained-model. Run python scripts/verify_offline_model.py to check its reconstructed ONNX hash.

Install the dependencies as shown in README.md and start the web service. Open http://127.0.0.1:5174/trained-model/InspectAI.html and select an aligned Bottle image. Inference runs in the browser on the local CPU. The API and Colab workflows can also be started as documented in the README.

The published snapshot excludes MVTec images and local inspection records. Model provenance, upstream terms and software notices are in frontend/public/trained-model/NOTICE.md. Obtain any dataset images from the official source under its terms.

Earlier local browser checks used the original MVTec examples. The repository browser test uses synthetic upload fixtures. Hosted checks for this snapshot are pending until GitHub Actions runs.
