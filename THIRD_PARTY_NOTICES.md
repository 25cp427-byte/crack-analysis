# Third-Party Notices & Attributions

CrackSHM — Structural Inspection System integrates, depends on, or references the following open-source software, pre-trained weights, and research repositories.

---

## 1. Li-Hubing/CrackQR-ImageAnalysis

- **Repository**: https://github.com/Li-Hubing/CrackQR-ImageAnalysis
- **Commit Inspected**: `04974e421a3ae3ae4ea7056ecfcbcf54d3b22d8a`
- **License**: Apache License, Version 2.0 (`Apache-2.0`)
- **Attribution**:
  Copyright (c) Li-Hubing (CrackQR-ImageAnalysis authors).
  Licensed under the Apache License, Version 2.0. You may obtain a copy of the License at http://www.apache.org/licenses/LICENSE-2.0.
  Associated publication: *Multi-scale crack localization and measurement through crowdsourced image analysis for housing safety surveys*, Engineering Structures (DOI: 10.1016/j.engstruct.2026.122372).
- **Files Adapted / Used**:
  - `models/segformer/mit.py` and `models/segformer/segformer.py` (adapted into `backend/app/services/segmentation/segformer_arch.py` with Apache-2.0 header preserved).
  - `trained_weights/segformer/20230407-024559-best_model.pth` (concrete crack SegFormer-B0 weights stored in `models/segformer/`).
  - Concepts from `scripts/qrcode_processing.py` and `scripts/crack_parameters_calculation.py` adapted for OpenCV QR perspective rectification and distance-transform crack width estimation.

---

## 2. Installed Python & Frontend Dependencies

- **PyTorch & TorchVision** (`https://pytorch.org/`): BSD-3-Clause License. Deep learning tensor runtime with CUDA acceleration and CPU fallback.
- **Ultralytics YOLOv8** (`https://github.com/ultralytics/ultralytics`): AGPL-3.0 (or Ultralytics Enterprise License). Used as an optional interchangeable YOLOv8 instance segmentation backend (`backend/app/services/segmentation/yolo_segmentor.py`) and standalone training framework (`training/train_yolov8_seg.py`). CrackSHM does not ship AGPL-restricted weights or generic COCO weights as crack detectors; users load their own trained crack-specific `.pt` weights.
- **SAHI (Slicing Aided Hyper Inference)** (`https://github.com/obss/sahi`): MIT License. Used for high-resolution tiled inference (`backend/app/services/segmentation/tiled_inference.py`).
- **OpenCV (`opencv-contrib-python`)** (`https://github.com/opencv/opencv`): Apache-2.0 License. Used for image quality verification, QR detection/decoding, perspective homography, distance transforms, and overlays.
- **Scikit-image** (`https://github.com/scikit-image/scikit-image`): BSD-3-Clause License. Used for Zhang-Suen / Lee skeletonization and connected-component region labeling.
- **NetworkX** (`https://github.com/networkx/networkx`): BSD-3-Clause License. Used for crack skeleton graph construction, endpoint/junction identification, and branch-length analysis.
- **FastAPI / Uvicorn / Pydantic / SQLAlchemy**: MIT License.
- **ReportLab** (`https://www.reportlab.com/`): BSD License. Used for A4 engineering PDF report generation.
- **ezdxf**: MIT License. Used for optional CAD DXF skeleton export.
- **React / TypeScript / Vite / Tailwind CSS / Lucide / Recharts**: MIT / ISC Licenses.

---

## 3. Research-Only & Unlicensed References (No Source Code Copied)

- **aneysait/crack-detection-yolo** (`https://github.com/aneysait/crack-detection-yolo`, commit `cef77b82d0c817f47a3b3cd5f7745d59d046782e`): Repository contains only `README.md` (states MIT in README, no source code or weights present). Referenced strictly for YOLOv8 training/inference workflow concepts.
- **s-du/WhatTheCrack** (`https://github.com/s-du/WhatTheCrack`, commit `67058568711ce8e4e0c69fc57e5da8092dbda744`): No license file is present in the repository. No source code or weights were copied. Browser-based mask painting, YOLOv8+SAHI tiling, NetworkX skeleton graph analysis, and DXF export were independently implemented using Apache-2.0/MIT/BSD libraries.
- **Li-Hubing/CrackSegFormer** (`https://github.com/Li-Hubing/CrackSegFormer`, commit `94eaa5adcef3577dc7b5d0e196ef1fd2fe30e54d`): No explicit license file is present in the repository. Referenced for SegFormer crack dataset preparation and validation metric methodology (`Precision`, `Recall`, `F1`, `Dice`, `IoU`).
