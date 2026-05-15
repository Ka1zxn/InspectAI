# Data flow

```mermaid
sequenceDiagram
  participant UI as Local React
  participant API as FastAPI and SQLite
  participant C as Colab GPU
  participant D as Drive
  UI->>API: Upload category and image
  API->>API: Validate and create v1 request
  UI->>API: Download request ZIP
  UI->>C: User uploads ZIP in notebook
  C->>D: Load versioned memory bank
  C->>C: Infer maps, scores and overlays
  C-->>UI: User downloads v1 result ZIP
  UI->>API: Import and validate checksums
  API->>API: Persist result, metadata and assets
  UI->>API: Read detail, history, dashboard
```
The import is a batch result. There is no live remote inference.
