# Testing Report

## 1. Automated Backend & Math Verification (`pytest`)

Command executed:
```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

Results (**10 passed in 68.07s**):

| Test Case | Category | Status | Verified Behavior |
|---|---|---|---|
| `test_health_models_and_references` | API & DB | PASSED | `/api/health`, `/api/models/status`, `/api/references` (9 repos) |
| `test_invalid_upload_rejected` | Security / Validation | PASSED | Non-image `.txt` upload rejected with HTTP 400 |
| `test_full_inspection_pipeline_with_real_concrete_photo` | End-to-End AI Pipeline | PASSED | Real `datasets/samples/crackqr_mr.jpg` upload, quality check, calibration, SegFormer-B0 inference, manual mask brush edit (`PUT /mask` -> v2), multi-inspection comparison, PDF (`%PDF`), CSV, JSON, DXF exports |
| `test_synthetic_horizontal_crack_width_length_area` | Synthetic Deterministic Math | PASSED | Known 200×10 px horizontal bar (0.2 mm/px) verified area = 80.0 mm², width 1.8–2.3 mm, length 180–202 px, orientation Horizontal |
| `test_synthetic_diagonal_crack_and_branching` | Synthetic Topology | PASSED | Y-branch skeleton verified 3 endpoints, ≥1 junction, ≥3 branches via NetworkX |
| `test_synthetic_empty_mask_no_crack` | Edge Case | PASSED | Zero-crack image reports 0 count, 0 area, 0.0% coverage |
| `test_synthetic_multiple_cracks_and_roi` | ROI & Uncalibrated | PASSED | ROI polygon filters out external crack; uncalibrated mode sets physical `mm` to `None` |
| `test_calibration_two_point_and_four_point` | Calibration | PASSED | 2-point planar scale (`50/250 = 0.2 mm/px`) and 4-point homography warp |
| `test_qr_generation_and_automatic_detection` | QR Calibration | PASSED | Printable 50 mm QR sheet generated, detected by OpenCV, and perspective-rectified |
| `test_classification_gating_uncalibrated` | Priority Gating | PASSED | Uncalibrated record gated to `Review required` |

## 2. Frontend Build & Type Verification

Command executed:
```powershell
cd frontend; npm.cmd run build
```
- `tsc -b` and `vite build` completed with exit code `0` (`dist/index.html`, CSS, JS bundle built cleanly).

## 3. Headless Chrome Browser E2E Verification

Executed against live FastAPI (`http://127.0.0.1:8000`) + Vite (`http://127.0.0.1:5173`) servers:
- Verified all 9 main desktop routes (`/`, `/inspections/new`, `/history`, `/compare`, `/reports`, `/methodology`, `/references`, `/settings`, `/about`) at `1440x900`.
- Exercised complete UI workflow: Step 1 creation → Step 2 upload of `datasets/samples/crackqr_mr.jpg` & OpenCV quality check → Step 3 automatic QR perspective calibration (`0.1055 mm/px`) → Step 4 local SegFormer-B0 AI analysis → Step 5 Results workspace rendering.
- Captured Desktop (`1440x900`) and Mobile (`390x844`) screenshots and verified `CONSOLE ERRORS: []` and `HTTP ERRORS: []`.

## 4. Hardware & Camera Notes

- Live WebRTC camera hardware capture (`getUserMedia`) requires physical webcam/mobile camera permission in a secure context (`localhost` or HTTPS) and could not be exercised against physical mobile camera optics inside automated headless test runs. Camera permission error handling and the device file capture fallback are implemented in `frontend/src/components/CameraCapture.tsx`.
