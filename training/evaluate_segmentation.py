"""Evaluate segmentation predictions against ground-truth masks and compute physical calibration error."""

import argparse
from pathlib import Path
import sys
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.segmentation.manager import segmentation_manager  # noqa: E402


def compute_binary_metrics(pred_mask: np.ndarray, gt_mask: np.ndarray):
    p = pred_mask > 127
    g = gt_mask > 127
    tp = int(np.sum(p & g))
    fp = int(np.sum(p & ~g))
    fn = int(np.sum(~p & g))
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    f1 = (2 * precision * recall) / max(1e-9, precision + recall)
    iou = tp / max(1, tp + fp + fn)
    dice = (2 * tp) / max(1, 2 * tp + fp + fn)
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "iou": iou,
        "dice": dice,
    }


def main():
    parser = argparse.ArgumentParser(description="Evaluate CrackSHM segmentation model on labeled test masks.")
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--masks", type=Path, required=True)
    parser.add_argument("--model", type=str, default="segformer_b0")
    parser.add_argument("--mode", type=str, default="standard")
    args = parser.parse_args()

    img_files = sorted(
        [p for p in args.images.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    )
    if not img_files:
        print("No evaluation images found.")
        return

    totals = {"precision": [], "recall": [], "f1": [], "iou": [], "dice": [], "ms": []}
    for img_path in img_files:
        mask_path = args.masks / f"{img_path.stem}.png"
        if not mask_path.is_file():
            mask_path = args.masks / img_path.name
        if not mask_path.is_file():
            continue

        bgr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
        gt = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        res = segmentation_manager.predict(model_id=args.model, image_bgr=bgr, analysis_mode=args.mode)
        m = compute_binary_metrics(res.binary_mask, gt)
        for k in ("precision", "recall", "f1", "iou", "dice"):
            totals[k].append(m[k])
        totals["ms"].append(res.inference_duration_ms)
        print(f"{img_path.name}: IoU={m['iou']:.3f} F1={m['f1']:.3f} Dice={m['dice']:.3f} ({res.inference_duration_ms:.1f} ms)")

    if totals["iou"]:
        print("\n=== Aggregate Validation Metrics ===")
        for k in ("precision", "recall", "f1", "iou", "dice"):
            print(f"Mean {k.upper()}: {np.mean(totals[k]):.4f}")
        print(f"Mean Inference Time: {np.mean(totals['ms']):.1f} ms")


if __name__ == "__main__":
    main()
