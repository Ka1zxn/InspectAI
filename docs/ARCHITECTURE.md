# Architecture

```mermaid
flowchart LR
 UI[React review app] --> API[FastAPI and SQLite]
 API --> Z[Versioned request ZIP]
 Z --> NB[Colab GPU notebook]
 NB --> D[Google Drive checkpoints and artifacts]
 NB --> R[Versioned result ZIP]
 R --> API
 API --> UI
```

The API stores uploads as normalized PNGs and does not import the torch model. Request and result IDs bind each image checksum and decision to a versioned model. Imports validate every image and checksum before writing results. MVTec evaluation labels remain cloud-side.
