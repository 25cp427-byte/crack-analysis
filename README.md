# CrackSHM — Structural Inspection System

[How to run CrackSHM on CPU or NVIDIA GPU and troubleshoot common issues](HOWTORUN.md)

**Full Project Title**: AI-Driven Crack Identification for Intelligent Structural Health Monitoring

CrackSHM is a local-first, full-stack structural engineering web application for concrete crack segmentation, perspective rectification, physical unit calibration, skeleton network analysis, historical progression comparison, and A4 PDF engineering report generation.

> **Engineering Notice**: CrackSHM is an engineering inspection assistance and screening documentation tool. It is **not** an autonomous structural safety certification system and cannot determine structural load capacity or crack depth from an ordinary RGB photograph.

---

## Key Features

- **Real Camera Capture & Upload**: Live `MediaDevices.getUserMedia()` integration (rear/front/external webcam, video-only permission) with framing guide, mobile file capture fallback, drag-and-drop upload, and EXIF orientation correction.
- **Image Quality Verification**: OpenCV Laplacian blur, brightness/exposure clipping, RMS contrast, resolution checks, and QR marker visibility screening.
- **Three Calibration Modes**:
  - **Mode A (Automatic QR Marker)**: Detects a square reference QR marker (default 50 mm), applies planar perspective homography, and computes mm/pixel. Includes a downloadable printable 50 mm QR sheet.
  - **Mode B (Manual Calibration)**: Interactive HTML5 Canvas two-point linear scale and four-point rectangular perspective rectification with zoom and pan.
  - **Mode C (Uncalibrated Analysis)**: Pixel-based crack metrics and coverage percentage without fabricating physical mm units.
- **Modular Local AI Segmentation**:
  - **SegFormer-B0** (Apache-2.0, adapted from `Li-Hubing/CrackQR-ImageAnalysis` with verified `20230407-024559-best_model.pth` weights).
  - **YOLOv8-Seg + SAHI** (optional crack-specific `.pt` weights via Ultralytics; generic COCO weights are intentionally disabled).
  - **Standard & High-Detail Modes**: Overlapping tiled inference with cosine/feather blending for hairline cracks.
  - **Hardware Acceleration**: Automatic NVIDIA CUDA GPU execution with automatic CPU fallback (and CUDA OOM fallback).
- **Crack Measurement & NetworkX Topology**:
  - Euclidean distance transform width (`min`, `max`, `avg`, `median`, width profile) sampled along interior skeleton pixels.
  - `skimage.morphology.skeletonize` + `networkx.Graph` 8-connected edge-weighted path length (`1.0` orthogonal, `√2` diagonal), endpoints, junctions, and branch counts.
  - PCA dominant orientation angle and visible geometric pattern classification.
- **Interactive Manual Correction**: Browser canvas brush/eraser, undo/redo, ROI box, 2-point ruler, and measurement recalculation with full version history.
- **Multi-Inspection Comparison & Exports**: ORB-RANSAC alignment check, uncertainty-aware progression trends, A4 ReportLab PDF reports, CSV, JSON, and CAD DXF skeleton exports.

---

## Windows Quick Start

### 1. Run Automated Setup

```powershell
.\setup.ps1
```

This checks for 64-bit CPython 3.10 through 3.14 and Node.js, creates `backend\.venv`, installs PyTorch (CUDA `cu128` if NVIDIA GPU is present, else CPU) and all backend/frontend dependencies, initializes SQLite (`storage\crackshm.db`), and verifies the SegFormer-B0 weights.

### 2. Start Development Servers

```powershell
.\start.ps1
```

- **Frontend UI**: http://127.0.0.1:5173
- **Phone on the same Wi-Fi**: Open the Network URL printed by Vite. Pass `-LocalOnly` for computer-only access.
- **Backend API**: http://127.0.0.1:8000 (Swagger Docs: http://127.0.0.1:8000/docs)

### 3. Mobile Camera Testing Over Local Wi-Fi (HTTPS)

Browsers require HTTPS (or `localhost`) for `navigator.mediaDevices.getUserMedia()`. To test live camera capture from a mobile phone on the same Wi-Fi:

```powershell
.\scripts\enable_https_dev.ps1
.\start.ps1 -Https
```

Then open `https://<YOUR-PC-LAN-IP>:5173` on your mobile browser (or use the built-in Device Camera File / Gallery fallback).

---

## Project Structure

```
Crack/
├── frontend/                  # React + TypeScript + Vite + Tailwind CSS
├── backend/                   # FastAPI + SQLAlchemy + OpenCV + PyTorch
│   ├── app/
│   │   ├── api/               # REST endpoints & repository reference metadata
│   │   ├── core/              # Settings & path-traversal / upload security
│   │   ├── database/          # SQLite ORM models & initialization
│   │   ├── schemas/           # Pydantic request schemas
│   │   └── services/          # Segmentation, calibration, measurement, reporting
│   ├── tests/                 # Pytest deterministic math & API workflow tests
│   └── requirements.txt
├── models/                    # Local model weights (segformer/ & yolov8/)
├── datasets/samples/          # Apache-2.0 sample test imagery
├── training/                  # Standalone SegFormer & YOLOv8-Seg training/eval scripts
├── storage/                   # Originals, processed visuals, masks, skeletons, PDFs, DB
├── scripts/                   # HTTPS dev helper scripts
├── docs/                      # Engineering, architecture, viva & testing docs
├── THIRD_PARTY_NOTICES.md
├── setup.ps1
└── start.ps1
```

---

## Documentation Index

- [Project Overview](docs/PROJECT_OVERVIEW.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Repository References](docs/REPOSITORY_REFERENCES.md)
- [Implementation Mapping](docs/IMPLEMENTATION_MAPPING.md)
- [Algorithm Explanation](docs/ALGORITHM_EXPLANATION.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [Model Setup](docs/MODEL_SETUP.md)
- [Model Validation](docs/MODEL_VALIDATION.md)
- [User Guide](docs/USER_GUIDE.md)
- [Testing Report](docs/TESTING_REPORT.md)
- [Limitations](docs/LIMITATIONS.md)
- [Viva Questions & Answers](docs/VIVA_QUESTIONS.md)
