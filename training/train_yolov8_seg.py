"""Standalone Ultralytics YOLOv8-Seg training script for crack instance segmentation.

Independent implementation using the official ultralytics package.
Requires a YOLO segmentation YAML dataset config (single class: 0 = crack)
split strictly by structural scene/photograph to prevent data leakage.
"""

import argparse
from pathlib import Path
import shutil
import torch
from ultralytics import YOLO


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8-Seg concrete crack segmentation model.")
    parser.add_argument("--data", type=str, required=True, help="Path to YOLO dataset yaml (e.g. configs/crack.yaml)")
    parser.add_argument("--base-model", type=str, default="yolov8n-seg.pt", help="Initial YOLOv8-seg architecture checkpoint")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--project", type=str, default="runs/crack_yolov8_seg")
    parser.add_argument("--export-to", type=Path, default=Path(__file__).resolve().parents[1] / "models" / "yolov8" / "best.pt")
    args = parser.parse_args()

    device = 0 if torch.cuda.is_available() else "cpu"
    model = YOLO(args.base_model)
    results = model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=device,
        project=args.project,
        name="train",
    )
    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    if best_pt.is_file():
        args.export_to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_pt, args.export_to)
        print(f"Trained crack weights copied to {args.export_to}")


if __name__ == "__main__":
    main()
