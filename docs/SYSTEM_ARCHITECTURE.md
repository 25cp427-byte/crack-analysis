# System Architecture

## High-Level Architecture

CrackSHM uses a decoupled client-server architecture designed for local Windows execution and optional LAN HTTPS mobile testing:

1. **Presentation Layer (`frontend/`)**:
   - React 18 + TypeScript + Vite + Tailwind CSS.
   - Communicates exclusively via `/api/*` REST calls (proxied by Vite in development).
   - HTML5 Canvas engines for manual calibration (`CalibrationCanvas.tsx`) and full-resolution mask annotation (`MaskEditorCanvas.tsx`).
   - WebRTC `navigator.mediaDevices.getUserMedia()` camera integration (`CameraCapture.tsx`).

2. **Application & AI Service Layer (`backend/app/`)**:
   - FastAPI async web framework + Uvicorn ASGI server.
   - Background job executor (`pipeline.py`) updating `AnalysisJob` progress in SQLite.
   - Interchangeable `BaseCrackSegmentor` interface supporting `SegFormerCrackSegmentor` and `YOLOv8CrackSegmentor`.
   - OpenCV image quality, QR/manual homography calibration, Scikit-image skeletonization, NetworkX graph topology, and ReportLab PDF generation.

3. **Persistence Layer (`storage/` + SQLite)**:
   - SQLite relational database (`storage/crackshm.db`) via SQLAlchemy 2.0 ORM.
   - Original images, rectified images, binary masks, skeletons, visualizations, and PDFs stored under organized directories inside `storage/` with path-traversal validation.

## Local Development vs. Public Deployment

- **Local Development (Default)**: Runs on `127.0.0.1:8000` (backend) and `localhost:5173` (frontend) without user authentication, processing all images strictly on local hardware.
- **Public / Multi-User Deployment**: If deployed on a shared network or cloud host, place FastAPI behind a TLS reverse proxy (Nginx/Caddy/IIS), add token/OAuth authentication and role-based access control on all `/api/*` endpoints, enforce strict rate limiting, and restrict CORS origins.
