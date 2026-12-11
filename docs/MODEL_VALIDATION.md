# Model Validation Status

## 1. Active Default Model: SegFormer-B0 (`CrackQR-ImageAnalysis`)

- **Model**: MixVisionTransformer-B0 + SegFormerHead (`num_classes=2`)
- **Weights Source**: `Li-Hubing/CrackQR-ImageAnalysis` (`20230407-024559-best_model.pth`, Apache-2.0)
- **Local Verification**:
  - Verified weight loading and patch-level softmax output on `datasets/samples/crackqr_mr.jpg` (class 0 background: 229,840 px; class 1 crack: 32,304 px on central 512×512 patch).
  - Verified full end-to-end segmentation, distance-transform width, NetworkX skeleton length, and PDF report generation on `datasets/samples/crackqr_mr.jpg`.

## 2. Independent Dataset & Physical Reference Validation Status

- **Dataset Metrics (Precision, Recall, F1, IoU, Dice)**: An independent ground-truth test dataset is **not** bundled in this workspace; therefore, CrackSHM explicitly does **not** fabricate or claim benchmark IoU/F1 percentages from unrun datasets. Use `training/evaluate_segmentation.py` against a licensed labeled concrete crack validation dataset to measure Precision, Recall, F1, IoU, and Dice locally.
- **Physical Measurement Accuracy**: Verified deterministically on synthetic known-dimension masks (`test_synthetic_horizontal_crack_width_length_area`: area error 0.0%, width within expected distance-transform bounds). Physical calibration error on field structures should be evaluated locally using a calibrated crack width comparator card alongside the printed 50 mm QR target.
