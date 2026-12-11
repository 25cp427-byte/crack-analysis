"""Standalone SegFormer-B0 crack segmentation training script.

Inspired by Li-Hubing/CrackSegFormer training concepts, independently implemented
using the Apache-2.0 SegFormer architecture in backend/app/services/segmentation/segformer_arch.py.

Dataset structure expected (with separate structure-level train/val/test splits to prevent leakage):
  dataset_dir/
    train/images/*.jpg|png
    train/masks/*.png          (crack pixels > 127, background <= 127)
    val/images/*.jpg|png
    val/masks/*.png
"""

import argparse
from pathlib import Path
import sys
import cv2
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.segmentation.segformer_arch import SegFormer  # noqa: E402
from app.services.segmentation.segformer_segmentor import SEGFORMER_MEAN, SEGFORMER_STD  # noqa: E402


class CrackPatchDataset(Dataset):
    def __init__(self, images_dir: Path, masks_dir: Path, img_size: int = 512):
        self.image_paths = sorted(
            [p for p in images_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
        )
        self.masks_dir = masks_dir
        self.img_size = img_size
        self.tf = transforms.Compose(
            [
                transforms.ToPILImage(),
                transforms.Resize((img_size, img_size)),
                transforms.ToTensor(),
                transforms.Normalize(mean=SEGFORMER_MEAN, std=SEGFORMER_STD),
            ]
        )

    def __len__(self):
        return len(self.image_paths)

    def __getitem__(self, idx: int):
        img_path = self.image_paths[idx]
        mask_path = self.masks_dir / f"{img_path.stem}.png"
        if not mask_path.is_file():
            mask_path = self.masks_dir / img_path.name

        bgr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        if mask is None:
            raise FileNotFoundError(f"Mask missing for {img_path.name}")

        mask_rs = cv2.resize(mask, (self.img_size, self.img_size), interpolation=cv2.INTER_NEAREST)
        target = (mask_rs > 127).astype(np.int64)
        return self.tf(rgb), torch.from_numpy(target)


def main():
    parser = argparse.ArgumentParser(description="Train SegFormer-B0 on concrete crack segmentation masks.")
    parser.add_argument("--dataset", type=Path, required=True, help="Root dataset folder with train/ and val/")
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--img-size", type=int, default=512)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--resume", type=Path, default=None, help="Optional pretrained .pth checkpoint for fine-tuning")
    parser.add_argument("--out", type=Path, default=ROOT / "models" / "segformer" / "custom_segformer.pth")
    args = parser.parse_args()

    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    train_ds = CrackPatchDataset(args.dataset / "train" / "images", args.dataset / "train" / "masks", args.img_size)
    val_ds = CrackPatchDataset(args.dataset / "val" / "images", args.dataset / "val" / "masks", args.img_size)
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)

    model = SegFormer(num_classes=2, phi="b0", pretrained=False)
    if args.resume and args.resume.is_file():
        ckpt = torch.load(str(args.resume), map_location="cpu", weights_only=False)
        model.load_state_dict(ckpt["model"] if isinstance(ckpt, dict) and "model" in ckpt else ckpt)
        print(f"Loaded pretrained weights for fine-tuning from {args.resume}")
    model = model.to(device)
    criterion = nn.CrossEntropyLoss(weight=torch.tensor([1.0, 4.0], device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)

    best_iou = 0.0
    args.out.parent.mkdir(parents=True, exist_ok=True)

    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        for imgs, targets in train_loader:
            imgs, targets = imgs.to(device), targets.to(device)
            optimizer.zero_grad()
            logits = model(imgs)["out"]
            loss = criterion(logits, targets)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())

        model.eval()
        inter, union = 0, 0
        with torch.no_grad():
            for imgs, targets in val_loader:
                imgs, targets = imgs.to(device), targets.to(device)
                preds = model(imgs)["out"].argmax(dim=1)
                inter += int(((preds == 1) & (targets == 1)).sum().item())
                union += int(((preds == 1) | (targets == 1)).sum().item())
        iou = inter / max(1, union)
        print(f"Epoch {epoch:03d}/{args.epochs} | Loss={total_loss/max(1,len(train_loader)):.4f} | Val Crack IoU={iou:.4f}")
        if iou >= best_iou:
            best_iou = iou
            torch.save({"model": model.state_dict(), "val_iou": best_iou, "epoch": epoch}, str(args.out))
            print(f"  Saved checkpoint -> {args.out}")


if __name__ == "__main__":
    main()
