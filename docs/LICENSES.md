# Licensing review

Check each item again before production use — licences change, and this is not legal advice.

| Component | Licence | What it means here |
|---|---|---|
| **Ultralytics YOLO** (training code, `yolov8*.pt` / `yolo11*.pt` pretrained weights) | **AGPL-3.0** (commercial Enterprise licence available) | Ultralytics states that models trained with its code are covered too. If you offer SmartRoad as a network service with an Ultralytics-trained model, you must release the **whole application's source under AGPL-3.0**, or buy an Enterprise licence. Fine for an open-source portfolio project — make the repository public under AGPL-3.0. Our inference service uses ONNX Runtime and its own decoder, but that does **not** remove obligations attached to the weights. |
| RDD2022 dataset | See the official release page | Read and record the licence and attribution requirements; cite the RDD2022 paper. |
| Your own / citizen photos | Your terms of service | Get consent for using submitted photos for training; blur faces and number plates before sharing datasets. |
| ONNX Runtime | MIT | — |
| OpenCV (`opencv-python-headless`) | Apache-2.0 (bundled FFmpeg: LGPL) | — |
| FastAPI, Starlette, Pydantic, SQLAlchemy, Alembic | MIT | — |
| psycopg | LGPL-3.0 | Used as an unmodified library. |
| PostgreSQL / PostGIS | PostgreSQL licence / GPL-2.0 | PostGIS runs as a separate server process. |
| React, MUI (core), Redux Toolkit, TanStack Query, React Router, Recharts, Framer Motion, Vite | MIT | MUI X (not used) has commercial tiers. |
| Leaflet / react-leaflet | BSD-2 / Hippocratic-2.1 | react-leaflet uses the Hippocratic licence — review it for your use. |
| leaflet.heat | BSD-2 | — |
| IBM Plex fonts | SIL OFL 1.1 | — |
| Label Studio / CVAT (optional tools) | Apache-2.0 / MIT | Run separately. |

## External services

| Service | Policy |
|---|---|
| OpenStreetMap tiles (`tile.openstreetmap.org`) | [Tile usage policy](https://operations.osmfoundation.org/policies/tiles/): attribution required, no heavy/production traffic, no bulk download. For production use a commercial/free-tier tile provider or self-host tiles; set `VITE_MAP_TILE_URL`. |
| OpenStreetMap data (road import) | ODbL — attribution "© OpenStreetMap contributors"; share-alike applies to derived databases you publish. |
| Supabase Storage (optional) | Supabase terms; free tier has limits. Local disk storage needs no external service. |
| LLM narrative (optional) | Off by default. Any OpenAI-compatible endpoint, e.g. a local Ollama server (model licences vary — check the model card). Never required. |

No paid API is required to run, test or deploy SmartRoad.
