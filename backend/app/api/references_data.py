"""Verified repository reference metadata served by /api/references."""

REPOSITORY_REFERENCES = [
    {
        "id": "crackqr",
        "name": "CrackQR-ImageAnalysis",
        "url": "https://github.com/Li-Hubing/CrackQR-ImageAnalysis",
        "author": "Li-Hubing",
        "license": "Apache-2.0",
        "integration_status": "Directly integrated",
        "commit_or_version": "04974e421a3ae3ae4ea7056ecfcbcf54d3b22d8a",
        "description": (
            "Official repository for 'Multi-scale crack localization and measurement through crowdsourced image analysis "
            "for housing safety surveys' (Engineering Structures, 2026)."
        ),
        "relevant_functionality": [
            "SegFormer-B0 crack segmentation architecture and trained weights",
            "QR-based perspective rectification and pixel-to-mm calibration",
            "Distance-transform crack width estimation",
        ],
        "crackshm_modules": [
            "backend/app/services/segmentation/segformer_arch.py",
            "backend/app/services/segmentation/segformer_segmentor.py",
            "backend/app/services/calibration/calibrator.py",
            "backend/app/services/measurement/crack_metrics.py",
        ],
        "weights_source": "models/segformer/20230407-024559-best_model.pth (Apache-2.0, 14.93 MB)",
        "limitations": (
            "Trained on 512x512 concrete patches; desktop OpenCV/pyzbar GUI replaced with headless FastAPI + Canvas; "
            "skeleton length calculation replaced with NetworkX pixel-graph edge weighting."
        ),
    },
    {
        "id": "crack_detection_yolo",
        "name": "crack-detection-yolo",
        "url": "https://github.com/aneysait/crack-detection-yolo",
        "author": "aneysait",
        "license": "README states MIT (no LICENSE file or source code in repo)",
        "integration_status": "Research reference",
        "commit_or_version": "cef77b82d0c817f47a3b3cd5f7745d59d046782e",
        "description": (
            "YOLOv8 concrete crack detection documentation repository. Inspection confirmed the repository currently "
            "contains only README.md without infer.py, train.py, or weights/best.pt."
        ),
        "relevant_functionality": [
            "YOLOv8 crack detection & training workflow structure",
            "Structured detection logging concepts",
        ],
        "crackshm_modules": [
            "backend/app/services/segmentation/yolo_segmentor.py",
            "training/train_yolov8_seg.py",
        ],
        "weights_source": "None available in repository",
        "limitations": "No executable code or weights exist in upstream repository; independently implemented via official Ultralytics.",
    },
    {
        "id": "whatthecrack",
        "name": "WhatTheCrack",
        "url": "https://github.com/s-du/WhatTheCrack",
        "author": "s-du",
        "license": "No license file (Pre-release)",
        "integration_status": "Independently implemented",
        "commit_or_version": "67058568711ce8e4e0c69fc57e5da8092dbda744",
        "description": (
            "Pre-release PySide6 desktop crack segmentation and network analysis concept using YOLOv8+SAHI, "
            "manual mask painting, NetworkX graph decomposition, and DXF export."
        ),
        "relevant_functionality": [
            "YOLOv8 + SAHI tiled inference workflow concept",
            "Browser-based manual brush/eraser mask correction workflow",
            "Skeleton endpoint/junction detection and DXF skeleton export",
        ],
        "crackshm_modules": [
            "frontend/src/components/MaskEditorCanvas.tsx",
            "backend/app/services/skeletonization/graph_analyzer.py",
            "backend/app/services/reporting/exporters.py",
        ],
        "weights_source": "Not reused due to missing repository license",
        "limitations": "No source code or weights copied due to absent license; all equivalent modules independently written.",
    },
    {
        "id": "cracksegformer",
        "name": "CrackSegFormer",
        "url": "https://github.com/Li-Hubing/CrackSegFormer",
        "author": "Li-Hubing",
        "license": "No license file specified",
        "integration_status": "Research reference",
        "commit_or_version": "94eaa5adcef3577dc7b5d0e196ef1fd2fe30e54d",
        "description": (
            "Deep learning crack segmentation training and evaluation repository accompanying "
            "'Automatic crack detection on concrete and asphalt surfaces using semantic segmentation network with hierarchical Transformer'."
        ),
        "relevant_functionality": [
            "SegFormer training configuration concepts",
            "Validation metric suite (Precision, Recall, F1, Dice, IoU)",
        ],
        "crackshm_modules": [
            "training/train_segformer.py",
            "training/evaluate_segmentation.py",
        ],
        "weights_source": "None reused directly (Apache-2.0 weights sourced from CrackQR-ImageAnalysis)",
        "limitations": "Used strictly as training and evaluation methodology reference.",
    },
    {
        "id": "ultralytics",
        "name": "Ultralytics YOLOv8",
        "url": "https://github.com/ultralytics/ultralytics",
        "author": "Ultralytics",
        "license": "AGPL-3.0 / Enterprise",
        "integration_status": "Installed dependency",
        "commit_or_version": ">=8.2.0",
        "description": "YOLOv8 instance segmentation training and inference framework.",
        "relevant_functionality": [
            "YOLOv8-seg model loading, GPU/CPU inference, confidence scores, and instance masks",
            "Standalone YOLOv8-seg crack model training",
        ],
        "crackshm_modules": [
            "backend/app/services/segmentation/yolo_segmentor.py",
            "training/train_yolov8_seg.py",
        ],
        "weights_source": "User-trained crack-specific weights at models/yolov8/best.pt (optional)",
        "limitations": "Requires crack-specific weights; generic COCO weights are never used as crack detectors.",
    },
    {
        "id": "sahi",
        "name": "SAHI",
        "url": "https://github.com/obss/sahi",
        "author": "OBSS",
        "license": "MIT",
        "integration_status": "Installed dependency",
        "commit_or_version": ">=0.11.16",
        "description": "Slicing Aided Hyper Inference library for high-resolution tiled object detection and segmentation.",
        "relevant_functionality": [
            "Overlapping patch slicing and high-resolution prediction merging for YOLOv8-seg",
        ],
        "crackshm_modules": [
            "backend/app/services/segmentation/yolo_segmentor.py",
            "backend/app/services/segmentation/segformer_segmentor.py",
        ],
        "weights_source": "N/A (inference wrapper)",
        "limitations": "Includes independent cosine-weighted / tile-stitching fallback when SAHI mask merging is unsupported.",
    },
    {
        "id": "opencv",
        "name": "OpenCV",
        "url": "https://github.com/opencv/opencv",
        "author": "OpenCV Team",
        "license": "Apache-2.0",
        "integration_status": "Installed dependency",
        "commit_or_version": ">=4.9.0",
        "description": "Computer vision library for quality checks, QR detection, homography, distance transforms, and visualization.",
        "relevant_functionality": [
            "Laplacian blur and luminance quality assessment",
            "QRCodeDetector & 4-point perspective homography",
            "Euclidean distance transform and mask overlays",
        ],
        "crackshm_modules": [
            "backend/app/services/image_processing/quality.py",
            "backend/app/services/calibration/calibrator.py",
            "backend/app/services/measurement/crack_metrics.py",
            "backend/app/services/comparison/comparator.py",
        ],
        "weights_source": "N/A",
        "limitations": "QR detection requires adequate marker contrast and >=12 px side length.",
    },
    {
        "id": "scikit_image",
        "name": "Scikit-image",
        "url": "https://github.com/scikit-image/scikit-image",
        "author": "scikit-image Team",
        "license": "BSD-3-Clause",
        "integration_status": "Installed dependency",
        "commit_or_version": ">=0.23.0",
        "description": "Scientific image processing library used for skeletonization and connected-component labeling.",
        "relevant_functionality": [
            "Topological skeleton extraction (skimage.morphology.skeletonize)",
            "8-connected component labeling and regionprops",
        ],
        "crackshm_modules": [
            "backend/app/services/skeletonization/graph_analyzer.py",
            "backend/app/services/measurement/crack_metrics.py",
        ],
        "weights_source": "N/A",
        "limitations": "Skeletonization assumes binary foreground cleanliness; speckles <16 px are filtered beforehand.",
    },
    {
        "id": "networkx",
        "name": "NetworkX",
        "url": "https://github.com/networkx/networkx",
        "author": "NetworkX Developers",
        "license": "BSD-3-Clause",
        "integration_status": "Installed dependency",
        "commit_or_version": ">=3.2.1",
        "description": "Graph theory library used for crack skeleton topology, endpoint/junction extraction, and exact edge lengths.",
        "relevant_functionality": [
            "8-connected pixel graph construction without double-counted diagonal chords",
            "Endpoint (degree 1) and junction (degree >= 3) classification",
            "Branch path length decomposition",
        ],
        "crackshm_modules": [
            "backend/app/services/skeletonization/graph_analyzer.py",
            "backend/app/services/reporting/exporters.py",
        ],
        "weights_source": "N/A",
        "limitations": "Dense map-cracking networks increase graph node count proportionally to skeleton pixels.",
    },
]

MODULE_MAPPING = [
    {"repo": "CrackQR-ImageAnalysis", "role": "SegFormer crack segmentation, QR calibration, perspective rectification, width math"},
    {"repo": "crack-detection-yolo", "role": "YOLOv8 crack detection research reference (README only)"},
    {"repo": "WhatTheCrack", "role": "Manual annotation, tiled detection, NetworkX & DXF workflow reference"},
    {"repo": "CrackSegFormer", "role": "SegFormer training and evaluation reference"},
    {"repo": "Ultralytics", "role": "YOLOv8-seg framework and standalone training"},
    {"repo": "SAHI", "role": "High-detail sliced inference with overlapping patches"},
    {"repo": "OpenCV", "role": "Image quality verification, QR detection, perspective warp, distance transform"},
    {"repo": "Scikit-image", "role": "Skeletonization and connected-component measurement"},
    {"repo": "NetworkX", "role": "Crack skeleton graph, junctions, endpoints, and branch lengths"},
]
