# REST API Documentation

Base URL (local development): `http://127.0.0.1:8000` (interactive OpenAPI docs at `/docs`).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service and SQLite database connectivity check |
| `GET` | `/api/models/status` | CUDA availability and weight readiness for SegFormer-B0 and YOLOv8-Seg |
| `POST` | `/api/inspections` | Create a new structural inspection record |
| `GET` | `/api/inspections` | Paginated inspection list with search/priority/calibration filters |
| `GET` | `/api/inspections/{id}` | Retrieve inspection metadata, image quality, calibration, and summary |
| `PATCH` | `/api/inspections/{id}` | Update inspection metadata |
| `POST` | `/api/inspections/{id}/duplicate` | Duplicate metadata into a new draft inspection |
| `DELETE` | `/api/inspections/{id}` | Delete inspection and cascade child records |
| `POST` | `/api/images/upload` | Upload JPG/PNG/WEBP image, EXIF-orient, generate thumbnail, run quality check |
| `POST` | `/api/images/quality-check` | Re-run quality checks against current thresholds |
| `GET` | `/api/calibration/printable-marker` | Download printable 50 mm QR calibration PNG sheet |
| `POST` | `/api/calibration/automatic` | Detect QR marker, rectify perspective, store `mm/px` calibration |
| `POST` | `/api/calibration/manual` | Store 2-point scale, 4-point perspective rectification, or uncalibrated mode |
| `POST` | `/api/inspections/{id}/analyse` | Enqueue background AI segmentation & measurement job (`202 Accepted`) |
| `GET` | `/api/inspections/{id}/status` | Poll real background job progress and errors |
| `GET` | `/api/inspections/{id}/results` | Retrieve versioned measurements, crack component table, and image URLs |
| `PUT` | `/api/inspections/{id}/mask` | Save manually edited mask PNG and create a new recalculated `AnalysisVersion` |
| `POST` | `/api/inspections/{id}/recalculate` | Recompute metrics from current mask and optional ROI polygon |
| `POST` | `/api/inspections/compare` | Compare 2+ inspections of the same member with ORB alignment & uncertainty gating |
| `GET` | `/api/inspections/{id}/report/pdf` | Generate and download A4 PDF engineering inspection report |
| `GET` | `/api/inspections/{id}/export/csv` | Export individual crack component measurements as CSV |
| `GET` | `/api/inspections/{id}/export/json` | Export complete structured inspection results as JSON |
| `GET` | `/api/inspections/{id}/export/dxf` | Export NetworkX crack skeleton graph as CAD DXF |
| `GET` | `/api/inspections/{id}/image/{kind}` | Safely stream `original`, `thumbnail`, `rectified`, `overlay`, `mask`, `skeleton_vis`, `width_heatmap`, `branch_vis`, `bbox_vis` |
| `GET` | `/api/references` | Repository attribution and module mapping |
| `GET` | `/api/dashboard/statistics` | Aggregate database statistics and trend chart data |
| `GET` / `PUT` | `/api/settings` | Read and update persistent application settings and screening rules |
