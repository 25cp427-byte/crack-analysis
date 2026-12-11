# YOLOv8-Seg Model Directory

Place crack-specific trained YOLOv8 segmentation weights here:
- `best.pt`

**Important**: CrackSHM intentionally does NOT use generic COCO-pretrained YOLOv8 weights (`yolov8n-seg.pt`, etc.) as a concrete crack detector. Train a crack-specific model on an appropriately licensed crack segmentation dataset using `training/train_yolov8_seg.py`.
