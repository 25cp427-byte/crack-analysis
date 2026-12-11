# Repository References & Evaluation

This document records the evaluation of all nine required repositories prior to implementing CrackSHM.

| # | Repository | URL | Author / Org | License Status | Integration Status | Commit / Version |
|---|---|---|---|---|---|---|
| 1 | CrackQR-ImageAnalysis | https://github.com/Li-Hubing/CrackQR-ImageAnalysis | Li-Hubing | Apache-2.0 (`LICENSE` verified) | **Directly Integrated** (SegFormer-B0 arch + weights + QR calibration adaptation) | `04974e421a3ae3ae4ea7056ecfcbcf54d3b22d8a` |
| 2 | crack-detection-yolo | https://github.com/aneysait/crack-detection-yolo | aneysait | README states MIT; no `LICENSE` file or source code | **Research Reference** (README only; no code/weights exist) | `cef77b82d0c817f47a3b3cd5f7745d59d046782e` |
| 3 | WhatTheCrack | https://github.com/s-du/WhatTheCrack | s-du | No license file (`None`) | **Research Reference / Independently Implemented** (no code/weights copied) | `67058568711ce8e4e0c69fc57e5da8092dbda744` |
| 4 | CrackSegFormer | https://github.com/Li-Hubing/CrackSegFormer | Li-Hubing | No license file (`None`) | **Research Reference** (training/evaluation methodology) | `94eaa5adcef3577dc7b5d0e196ef1fd2fe30e54d` |
| 5 | Ultralytics | https://github.com/ultralytics/ultralytics | Ultralytics | AGPL-3.0 / Enterprise | **Installed Dependency** (optional YOLOv8-seg engine & training script) | `>=8.2.0` |
| 6 | SAHI | https://github.com/obss/sahi | OBSS | MIT | **Installed Dependency** (with independent overlapping tile mask stitcher) | `>=0.11.16` |
| 7 | OpenCV | https://github.com/opencv/opencv | OpenCV | Apache-2.0 | **Installed Dependency** | `>=4.9.0` |
| 8 | Scikit-image | https://github.com/scikit-image/scikit-image | scikit-image | BSD-3-Clause | **Installed Dependency** | `>=0.23.0` |
| 9 | NetworkX | https://github.com/networkx/networkx | NetworkX | BSD-3-Clause | **Installed Dependency** | `>=3.2.1` |

---

## Detailed Repository Evaluations

### 1. CrackQR-ImageAnalysis
- **Research purpose**: Multi-scale concrete crack localization, QR perspective correction, and quantitative crack width/length/area/angle measurement.
- **Actual files inspected**: `README.md`, `LICENSE`, `requirements.txt`, `main.py`, `models/segformer/mit.py`, `models/segformer/segformer.py`, `scripts/batch_predict.py`, `scripts/crack_parameters_calculation.py`, `scripts/qrcode_processing.py`, `scripts/image_processing.py`, `scripts/image_processor.py`, `scripts/modules.py`.
- **Actual code/weights reused (Apache-2.0)**:
  - SegFormer-B0 backbone and decode head (`mit.py`, `segformer.py`) adapted into `backend/app/services/segmentation/segformer_arch.py`.
  - Pre-trained concrete crack weights `trained_weights/segformer/20230407-024559-best_model.pth` (14.93 MB) downloaded to `models/segformer/20230407-024559-best_model.pth`.
  - Sample test images (`images/MR.jpg`, `images/LR.jpg`, `qr_images/00002-3089035605.png`) saved in `datasets/samples/`.
- **Independently implemented improvements**:
  - Replaced `pyzbar` (which requires external `libzbar` Windows DLLs) with OpenCV `QRCodeDetector` + `QRCodeDetectorAruco` + CLAHE multi-scale fallback.
  - Replaced `CrackQR`'s `np.argwhere` consecutive-pixel length loop (which sums scanline jumps rather than graph edges) with proper NetworkX skeleton graph edge length integration.
  - Replaced desktop OpenCV GUI callbacks with REST API + HTML5 Canvas interactive tools.
- **Known limitations**: Weights are trained on `512x512` concrete crack patches normalized with `mean=(0.570, 0.564, 0.555), std=(0.102, 0.102, 0.102)`; extreme lighting or non-concrete textures can still produce false positives requiring manual mask correction.

### 2. aneysait/crack-detection-yolo
- **Actual files inspected**: `README.md` (only file in repository).
- **Findings**: Despite documenting `infer.py`, `train.py`, and `weights/best.pt` in its README, none of those files exist in the repository (`tree` has a single blob `README.md`).
- **Independently implemented**: Implemented YOLOv8-seg inference (`backend/app/services/segmentation/yolo_segmentor.py`) and standalone training (`training/train_yolov8_seg.py`) directly using official `ultralytics`.

### 3. s-du/WhatTheCrack
- **Actual files inspected**: `README.md`, `requirements.txt`, `segment_engine.py`, repository tree (`main.py`, `widgets.py`, `sahi/`, `ui/interface.ui`, `resources/other/best.pt`).
- **License status**: No `LICENSE` file or license declaration exists in the repository.
- **Code reused**: **None**. Due to missing reuse license, no source code or weights were copied.
- **Independently implemented**:
  - Browser-based HTML5 Canvas mask brush/eraser with undo/redo and coordinate mapping.
  - Overlapping patch tiled inference and mask stitching.
  - `skimage.morphology.skeletonize` + 3x3 neighbor-count convolution for endpoints (degree 1) and junctions (degree >= 3) + `networkx.Graph` edge decomposition + `ezdxf` DXF export.

### 4. Li-Hubing/CrackSegFormer
- **Actual files inspected**: `README.md`, `requirements.txt`, repository tree (`models/`, `tools/`, `dataset/`, `logs/`).
- **License status**: No `LICENSE` file present.
- **Usage**: Research reference for SegFormer training parameters, data augmentation, and validation metric computation (`Precision`, `Recall`, `F1`, `Dice`, `IoU`).

### 5-9. Installed Libraries (Ultralytics, SAHI, OpenCV, Scikit-image, NetworkX)
- Installed via `pip` in `backend/.venv` with explicit version constraints in `backend/requirements.txt` and attribution in `THIRD_PARTY_NOTICES.md`.
