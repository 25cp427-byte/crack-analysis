# Model Setup & Training Guide

## 1. Verified Default Model: SegFormer-B0 (CrackQR Apache-2.0)

- **Location**: `models/segformer/20230407-024559-best_model.pth` (14.93 MB)
- **Source**: `https://github.com/Li-Hubing/CrackQR-ImageAnalysis` (Apache-2.0 License)
- **Architecture**: MixVisionTransformer-B0 + SegFormerHead (`num_classes=2`), 512×512 patch inference.
- **Setup**: Automatically downloaded by `setup.ps1`.

## 2. Optional Model: Crack-Specific YOLOv8-Seg (`models/yolov8/best.pt`)

CrackSHM does **not** use generic COCO-pretrained YOLOv8 weights as a crack detector. Because `aneysait/crack-detection-yolo` contains no weights and `s-du/WhatTheCrack` has no explicit reuse license, YOLOv8-Seg is left optional until you supply crack-specific trained weights.

### Training Your Own Crack Models

Use publicly and appropriately licensed concrete crack segmentation datasets (e.g., Crack500, DeepCrack, Concrete Crack Segmentation datasets with clear licenses) split strictly by structural photograph/scene to avoid data leakage:

```powershell
# Train SegFormer-B0
.\backend\.venv\Scripts\python.exe training\train_segformer.py --dataset datasets\my_cracks --epochs 40 --batch-size 4

# Train YOLOv8-Seg
.\backend\.venv\Scripts\python.exe training\train_yolov8_seg.py --data datasets\my_yolo_cracks\crack.yaml --epochs 80 --imgsz 640

# Evaluate IoU, Dice, Precision, Recall, F1
.\backend\.venv\Scripts\python.exe training\evaluate_segmentation.py --images datasets\my_cracks\val\images --masks datasets\my_cracks\val\masks
```

Hardware recommendations: NVIDIA RTX GPU (4 GB+ VRAM, e.g., RTX 3050 Laptop GPU) for training; inference supports both CUDA and CPU fallback.

## Bundled prototype and optional area model

The [epoch 29 model](EPOCH29.md) is the latest custom snapshot. The [epoch 15 model](../models/segformer/README.md) ships in Git and is available after backend startup. The optional OpenSistemas YOLOv8m checkpoint is separate. See [source, license and checksums](../models/yolov8/OpenSistemas-source.txt). Only use trusted model files.
