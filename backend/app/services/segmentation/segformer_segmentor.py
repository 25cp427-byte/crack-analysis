import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
import torch
from torchvision import transforms
from PIL import Image

from app.core.config import settings
from app.services.segmentation.base import BaseCrackSegmentor, SegmentationResult
from app.services.segmentation.segformer_arch import SegFormer


# Normalization statistics used during CrackQR SegFormer-B0 training
SEGFORMER_MEAN = (0.570, 0.564, 0.555)
SEGFORMER_STD = (0.102, 0.102, 0.102)
CRACK_CLASS_INDEX = 1


def hairline_candidates(scores, threshold):
    """Grow supported fine lines from stronger seeds, for human review only."""
    seed = min(0.18, threshold * 0.4)
    low = seed * 0.3
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        (scores >= low).astype(np.uint8), connectivity=8
    )
    keep = np.zeros(count, dtype=bool)
    keep[labels[scores >= seed]] = True
    keep[0] = False
    keep &= stats[:, cv2.CC_STAT_AREA] >= 12
    keep &= np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]) >= 8
    return keep[labels].astype(np.uint8) * 255


class ModelWeightsMissingError(RuntimeError):
    pass


def _resolve_device(device_mode: str) -> Tuple[torch.device, List[str]]:
    warnings: List[str] = []
    mode = (device_mode or "auto").lower()
    if mode == "cpu":
        return torch.device("cpu"), warnings
    if mode == "cuda" or mode == "gpu":
        if torch.cuda.is_available():
            return torch.device("cuda:0"), warnings
        warnings.append("GPU requested but CUDA is unavailable; automatically fell back to CPU.")
        return torch.device("cpu"), warnings
    if torch.cuda.is_available():
        return torch.device("cuda:0"), warnings
    return torch.device("cpu"), warnings


def _feather_weight_window(size: int) -> np.ndarray:
    """2D smooth cosine blending window to suppress seam artifacts across overlapping patches."""
    if size <= 16:
        return np.ones((size, size), dtype=np.float32)
    win_1d = np.hanning(size).astype(np.float32)
    win_1d = np.clip(win_1d, 0.08, 1.0)
    return np.outer(win_1d, win_1d).astype(np.float32)


class SegFormerCrackSegmentor(BaseCrackSegmentor):
    model_id = "segformer_b0"
    display_name = "Width review - SegFormer-B0 (CrackQR Apache-2.0)"
    version = "CrackQR-20230407-B0"

    def __init__(self, weights_path: Optional[Path] = None):
        self.weights_path = Path(weights_path or settings.SEGFORMER_WEIGHTS_PATH)
        self._model: Optional[SegFormer] = None
        self._loaded_device: Optional[str] = None
        self._transform = transforms.Compose(
            [
                transforms.Resize((512, 512)),
                transforms.ToTensor(),
                transforms.Normalize(mean=SEGFORMER_MEAN, std=SEGFORMER_STD),
            ]
        )

    def is_available(self) -> bool:
        return self.weights_path.is_file() and self.weights_path.stat().st_size > 1_000_000

    def status_info(self) -> Dict[str, Any]:
        cuda_avail = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if cuda_avail else None
        return {
            "model_id": self.model_id,
            "display_name": self.display_name,
            "version": self.version,
            "available": self.is_available(),
            "weights_path": str(self.weights_path),
            "weights_size_mb": round(self.weights_path.stat().st_size / (1024 * 1024), 2)
            if self.weights_path.is_file()
            else 0.0,
            "cuda_available": cuda_avail,
            "gpu_name": gpu_name,
            "loaded": self._model is not None,
            "loaded_device": self._loaded_device,
            "license": "Apache-2.0 (adapted from Li-Hubing/CrackQR-ImageAnalysis)",
            "confidence_supported": True,
            "notes": (
                "Validated concrete crack semantic segmentation weights loaded locally."
                if self.is_available()
                else f"Missing SegFormer weights at {self.weights_path}."
            ),
        }

    def _ensure_loaded(self, device: torch.device) -> SegFormer:
        if not self.is_available():
            raise ModelWeightsMissingError(
                f"SegFormer weights not found at '{self.weights_path}'. "
                "Run setup.ps1 or see docs/MODEL_SETUP.md to download the Apache-2.0 CrackQR weights."
            )
        target_dev_str = str(device)
        if self._model is None:
            model = SegFormer(num_classes=2, phi="b0", pretrained=False)
            state = torch.load(str(self.weights_path), map_location="cpu", weights_only=False)
            if isinstance(state, dict) and "model" in state:
                model.load_state_dict(state["model"])
            else:
                model.load_state_dict(state)
            model.eval()
            self._model = model
        if self._loaded_device != target_dev_str:
            self._model.to(device)
            self._loaded_device = target_dev_str
        return self._model

    def _infer_patch_batch(
        self, model: SegFormer, patches_rgb: List[np.ndarray], device: torch.device
    ) -> np.ndarray:
        tensors = [self._transform(Image.fromarray(p)) for p in patches_rgb]
        batch = torch.stack(tensors, dim=0).to(device)
        with torch.no_grad():
            out = model(batch)["out"]
            probs = torch.softmax(out, dim=1)[:, CRACK_CLASS_INDEX, :, :]
        return probs.detach().cpu().numpy().astype(np.float32)

    def predict(
        self,
        image_bgr: np.ndarray,
        analysis_mode: str = "standard",
        device_mode: str = "auto",
        conf_threshold: float = 0.25,
        seg_threshold: float = 0.50,
        patch_size: int = 512,
        patch_overlap: float = 0.25,
    ) -> SegmentationResult:
        t0 = time.perf_counter()
        device, warnings = _resolve_device(device_mode)
        model = self._ensure_loaded(device)

        h, w = image_bgr.shape[:2]
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        mode = (analysis_mode or "standard").lower()

        # Standard mode uses non-overlapping 512x512 tiling for large images or single-pass for <=640px
        # High-detail mode uses configurable overlapping patches + cosine blending
        if mode == "high_detail":
            eff_patch = max(256, min(1024, int(patch_size)))
            overlap = float(np.clip(patch_overlap, 0.10, 0.60))
        else:
            eff_patch = 512
            overlap = 0.0 if max(h, w) <= 640 else 0.125

        def tiled(frame, blend):
            nonlocal device, model
            # Leave room for the trainer on shared laptop GPUs.
            batch_size = 2
            if device.type == "cuda":
                batch_size = 1 if torch.cuda.get_device_properties(device).total_memory <= 4 * 1024**3 else 4
            try:
                return self._run_tiled_prob_map(
                    model, frame, device, eff_patch, blend, batch_size=batch_size
                )
            except RuntimeError as exc:
                if device.type != "cuda" or "out of memory" not in str(exc).lower():
                    raise
                torch.cuda.empty_cache()
                warnings.append("Insufficient GPU memory (CUDA OOM) during inference; fell back to CPU.")
                device = torch.device("cpu")
                model = self._ensure_loaded(device)
                return self._run_tiled_prob_map(model, frame, device, eff_patch, blend, batch_size=2)

        prob_map = tiled(rgb, overlap)
        review = None
        extra = {}
        if mode in ("high_detail", "hairline"):
            # Cap the second pass to avoid expanding very large field photos.
            scale = max(1.0, min(1.5, (12000000 / (h * w)) ** 0.5))
            frame = rgb
            if mode == "hairline":
                lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
                lab[:, :, 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(lab[:, :, 0])
                frame = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
                del lab
            if scale > 1:
                frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            elif mode == "high_detail":
                # Use a smaller second view if magnification would exceed the budget.
                scale = 0.75
                frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            blend = overlap if mode == "high_detail" else 0.25
            detail = cv2.resize(tiled(frame, blend), (w, h), interpolation=cv2.INTER_LINEAR)
            extra = {"detail_scale": scale, "detail_overlap": blend}
            if mode == "high_detail":
                prob_map = cv2.addWeighted(prob_map, 0.6, detail, 0.4, 0)
            else:
                # Keep the standard pass untouched for measurements and reports.
                review = hairline_candidates(np.maximum(prob_map, detail), float(np.clip(seg_threshold, 0.05, 0.95)))
                warnings.append("Amber hairline candidates require visual review and are excluded from measurements.")

        thresh = float(np.clip(seg_threshold, 0.05, 0.95))
        binary_mask = ((prob_map >= thresh).astype(np.uint8)) * 255

        crack_pixels = prob_map[binary_mask > 0]
        mean_conf = float(np.mean(crack_pixels)) if crack_pixels.size > 0 else None

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SegmentationResult(
            binary_mask=binary_mask,
            probability_map=prob_map,
            instance_masks=[],
            bboxes=[],
            confidences=[],
            model_name=self.model_id,
            model_version=self.version,
            device_used=str(device),
            analysis_mode=mode,
            inference_duration_ms=round(elapsed_ms, 2),
            image_width=w,
            image_height=h,
            confidence_available=True,
            mean_confidence=round(mean_conf, 4) if mean_conf is not None else None,
            warnings=warnings,
            review_mask=review,
            metadata={
                **extra,
                "patch_size": eff_patch,
                "patch_overlap": overlap,
                "seg_threshold": thresh,
            },
        )

    def _run_tiled_prob_map(
        self,
        model: SegFormer,
        rgb: np.ndarray,
        device: torch.device,
        patch_size: int,
        overlap: float,
        batch_size: int = 4,
    ) -> np.ndarray:
        h, w = rgb.shape[:2]
        if max(h, w) <= patch_size and overlap == 0.0:
            # Pad to square patch_size with reflect border to preserve aspect ratio
            pad_h = max(0, patch_size - h)
            pad_w = max(0, patch_size - w)
            padded = cv2.copyMakeBorder(rgb, 0, pad_h, 0, pad_w, cv2.BORDER_REFLECT_101)
            probs = self._infer_patch_batch(model, [padded], device)[0]
            if probs.shape != (patch_size, patch_size):
                probs = cv2.resize(probs, (patch_size, patch_size), interpolation=cv2.INTER_LINEAR)
            return probs[:h, :w]

        step = max(64, int(round(patch_size * (1.0 - overlap))))
        xs = list(range(0, max(1, w - patch_size + 1), step))
        if not xs or xs[-1] + patch_size < w:
            xs.append(max(0, w - patch_size))
        ys = list(range(0, max(1, h - patch_size + 1), step))
        if not ys or ys[-1] + patch_size < h:
            ys.append(max(0, h - patch_size))

        # Handle images smaller than patch_size in one dimension
        pad_right = max(0, patch_size - w)
        pad_bottom = max(0, patch_size - h)
        work_rgb = (
            cv2.copyMakeBorder(rgb, 0, pad_bottom, 0, pad_right, cv2.BORDER_REFLECT_101)
            if (pad_right > 0 or pad_bottom > 0)
            else rgb
        )
        wh, ww = work_rgb.shape[:2]

        accum = np.zeros((wh, ww), dtype=np.float32)
        weights = np.zeros((wh, ww), dtype=np.float32)
        window = _feather_weight_window(patch_size) if overlap > 0 else np.ones((patch_size, patch_size), dtype=np.float32)

        coords: List[Tuple[int, int]] = [(x, y) for y in ys for x in xs]
        for idx in range(0, len(coords), batch_size):
            batch_coords = coords[idx : idx + batch_size]
            patches = [work_rgb[y : y + patch_size, x : x + patch_size] for (x, y) in batch_coords]
            batch_probs = self._infer_patch_batch(model, patches, device)
            for (x, y), p in zip(batch_coords, batch_probs):
                if p.shape != (patch_size, patch_size):
                    p = cv2.resize(p, (patch_size, patch_size), interpolation=cv2.INTER_LINEAR)
                accum[y : y + patch_size, x : x + patch_size] += p * window
                weights[y : y + patch_size, x : x + patch_size] += window

        prob_map = accum / np.maximum(weights, 1e-6)
        return prob_map[:h, :w]
