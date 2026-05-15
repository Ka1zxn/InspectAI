# API and portable packages

Local API runs on loopback port 8002. Swagger is available at `/docs`. The backend does not load a model.

- `POST /api/v1/inspections` accepts a category and up to 20 PNG/JPEG uploads. Each image is normalized to EXIF-oriented RGB PNG and capped at 12 MiB / 8 megapixels.
- `GET /api/v1/inspections/export?request_id=<uuid>` exports a request ZIP.
- `POST /api/v1/results/import` accepts the Colab results ZIP.
- `GET /api/v1/inspections`, `GET /api/v1/inspections/{id}`, `GET /api/v1/reports/{id}` expose history, detail and report.
- `GET /api/v1/dashboard`, `/categories`, `/models`, `/metrics`, and `/experiments` expose saved metadata and measured results.

V1 ZIP files are uncompressed. The API reads members by exact name and never extracts them. It limits archive bytes and entries, rejects duplicate names, validates Pydantic schemas, SHA-256, image signature, dimensions and exact declared asset names. Result imports verify category, request IDs and image hashes before writing. Repeated valid imports return a deduplication response. Scores are raw distances, not probabilities. JSON errors use FastAPI's structured detail response.
