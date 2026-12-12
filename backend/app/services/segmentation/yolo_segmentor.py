import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
import torch

from app.core.config import settings
from app.services.segmentation.base import BaseCrackSegmentor, SegmentationResult
from app.services.segmentation.segformer_segmentor import ModelWeightsMissingError, _resolve_device


class YOLOv8CrackSegmentor(BaseCrackSegmentor):
    model_id = "yolov8_seg"
    display_name = "Crack area - YOLOv8-Seg (Ultralytics + SAHI)"
    version = "Ultralytics-YOLOv8-Seg"

    def __init__(self, weights_path: Optional[Path] = None):
        self.weights_path = Path(weights_path or settings.YOLOV8_WEIGHTS_PATH)
        self._yolo = None
        self._loaded_device: Optional[str] = None

    def is_available(self) -> bool:
        return self.weights_path.is_file() and self.weights_path.stat().st_size > 500_000

    def status_info(self) -> Dict[str, Any]:
        cuda_avail = torch.cuda.is_available()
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
            "gpu_name": torch.cuda.get_device_name(0) if cuda_avail else None,
            "loaded": self._yolo is not None,
            "loaded_device": self._loaded_device,
            "license": "AGPL-3.0 / Ultralytics Enterprise (user-supplied crack weights)",
            "confidence_supported": True,
            "notes": (
                "Crack-specific YOLOv8-seg weights found locally."
                if self.is_available()
                else (
                    f"Optional YOLOv8 crack weights not found at {self.weights_path}. "
                    "Generic COCO weights are intentionally disabled; train crack weights via training/train_yolov8_seg.py."
                )
            ),
        }

    def _ensure_loaded(self):
        if not self.is_available():
            raise ModelWeightsMissingError(
                f"Crack-specific YOLOv8 segmentation weights not found at '{self.weights_path}'. "
                "Generic COCO YOLO weights cannot be used for concrete crack detection. "
                "Use SegFormer-B0 or train a YOLOv8-seg crack model with training/train_yolov8_seg.py."
            )
        if self._yolo is None:
            from ultralytics import YOLO

            self._yolo = YOLO(str(self.weights_path))
        return self._yolo

    def predict(
        self,
        image_bgr: np.ndarray,
        analysis_mode: str = "standard",
        device_mode: str = "auto",
        conf_threshold: float = 0.25,
        seg_threshold: float = 0.50,
        patch_size: int = 640,
        patch_overlap: float = 0.25,
    ) -> SegmentationResult:
        t0 = time.perf_counter()
        device, warnings = _resolve_device(device_mode)
        yolo = self._ensure_loaded()
        h, w = image_bgr.shape[:2]
        mode = (analysis_mode or "standard").lower()
        dev_str = "cuda:0" if device.type == "cuda" else "cpu"

        try:
            if mode == "high_detail":
                result = self._predict_high_detail(
                    yolo, image_bgr, dev_str, conf_threshold, patch_size, patch_overlap, warnings
                )
            else:
                result = self._predict_standard(yolo, image_bgr, dev_str, conf_threshold)
        except RuntimeError as exc:
            if "out of memory" in str(exc).lower() and device.type == "cuda":
                torch.cuda.empty_cache()
                warnings.append("Insufficient GPU memory during YOLOv8 inference; fell back to CPU.")
                dev_str = "cpu"
                if mode == "high_detail":
                    result = self._predict_high_detail(
                        yolo, image_bgr, dev_str, conf_threshold, patch_size, patch_overlap, warnings
                    )
                else:
                    result = self._predict_standard(yolo, image_bgr, dev_str, conf_threshold)
            else:
                raise

        binary_mask, instance_masks, bboxes, confs = result
        mean_conf = float(np.mean(confs)) if confs else None
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self._loaded_device = dev_str

        return SegmentationResult(
            binary_mask=binary_mask,
            probability_map=None,
            instance_masks=instance_masks,
            bboxes=bboxes,
            confidences=confs,
            model_name=self.model_id,
            model_version=self.version,
            device_used=dev_str,
            analysis_mode=mode,
            inference_duration_ms=round(elapsed_ms, 2),
            image_width=w,
            image_height=h,
            confidence_available=bool(confs),
            mean_confidence=round(mean_conf, 4) if mean_conf is not None else None,
            warnings=warnings,
            metadata={"patch_size": patch_size, "patch_overlap": patch_overlap},
        )

    def _predict_standard(
        self, yolo, image_bgr: np.ndarray, device_str: str, conf_threshold: float
    ) -> Tuple[np.ndarray, List[np.ndarray], List[List[float]], List[float]]:
        h, w = image_bgr.shape[:2]
        preds = yolo.predict(
            source=image_bgr, conf=conf_threshold, device=device_str, verbose=False
        )
        combined = np.zeros((h, w), dtype=np.uint8)
        inst_masks: List[np.ndarray] = []
        bboxes: List[List[float]] = []
        confs: List[float] = []

        if preds and preds[0].masks is not None:
            masks_tensor = preds[0].masks.data.cpu().numpy()
            boxes = preds[0].boxes
            for idx, m in enumerate(masks_tensor):
                resized = cv2.resize(m.astype(np.float32), (w, h), interpolation=cv2.INTER_NEAREST)
                bin_m = (resized > 0.5).astype(np.uint8) * 255
                combined = np.maximum(combined, bin_m)
                inst_masks.append(bin_m)
                if boxes is not None and idx < len(boxes):
                    bboxes.append([float(v) for v in boxes.xyxy[idx].cpu().tolist()])
                    confs.append(float(boxes.conf[idx].cpu().item()))
        return combined, inst_masks, bboxes, confs

    def _predict_high_detail(
        self,
        yolo,
        image_bgr: np.ndarray,
        device_str: str,
        conf_threshold: float,
        patch_size: int,
        patch_overlap: float,
        warnings: List[str],
    ) -> Tuple[np.ndarray, List[np.ndarray], List[List[float]], List[float]]:
        """Attempt SAHI sliced prediction; fall back to independent overlapping tile stitching if mask merging yields empty/unsupported output."""
        h, w = image_bgr.shape[:2]
        eff_patch = max(320, min(1280, int(patch_size)))
        overlap = float(np.clip(patch_overlap, 0.15, 0.55))

        try:
            from sahi import AutoDetectionModel
            from sahi.predict import get_sliced_prediction

            rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
            sahi_model = AutoDetectionModel.from_pretrained(
                model_type="ultralytics",
                model_path=str(self.weights_path),
                confidence_threshold=conf_threshold,
                device=device_str,
            )
            sahi_res = get_sliced_prediction(
                rgb,
                sahi_model,
                slice_height=eff_patch,
                slice_width=eff_patch,
                overlap_height_ratio=overlap,
                overlap_width_ratio=overlap,
                verbose=0,
            )
            combined = np.zeros((h, w), dtype=np.uint8)
            inst_masks: List[np.ndarray] = []
            bboxes: List[List[float]] = []
            confs: List[float] = []
            for pred in sahi_res.object_prediction_list:
                if pred.mask is not None:
                    bm = (np.asarray(pred.mask.bool_mask).astype(np.uint8)) * 255
                    if bm.shape != (h, w):
                        bm = cv2.resize(bm, (w, h), interpolation=cv2.INTER_NEAREST)
                    combined = np.maximum(combined, bm)
                    inst_masks.append(bm)
                    bboxes.append([float(v) for v in pred.bbox.to_xyxy()])
                    confs.append(float(pred.score.value))
            if sahi_res.object_prediction_list and not inst_masks:
                warnings.append("SAHI returned detections without merged masks; used independent tile stitcher.")
                return self._independent_tile_stitch(yolo, image_bgr, device_str, conf_threshold, eff_patch, overlap)
            return combined, inst_masks, bboxes, confs
        except Exception as exc:
            warnings.append(f"SAHI sliced inference fallback ({exc}); used independent overlapping tile stitcher.")
            return self._independent_tile_stitch(yolo, image_bgr, device_str, conf_threshold, eff_patch, overlap)

    def _independent_tile_stitch(
        self,
        yolo,
        image_bgr: np.ndarray,
        device_str: str,
        conf_threshold: float,
        patch_size: int,
        overlap: float,
    ) -> Tuple[np.ndarray, List[np.ndarray], List[List[float]], List[float]]:
        h, w = image_bgr.shape[:2]
        step = max(64, int(round(patch_size * (1.0 - overlap))))
        combined = np.zeros((h, w), dtype=np.uint8)
        bboxes: List[List[float]] = []
        confs: List[float] = []

        xs = list(range(0, max(1, w - patch_size + 1), step))
        if not xs or xs[-1] + patch_size < w:
            xs.append(max(0, w - patch_size))
        ys = list(range(0, max(1, h - patch_size + 1), step))
        if not ys or ys[-1] + patch_size < h:
            ys.append(max(0, h - patch_size))

        for y in ys:
            for x in xs:
                tile = image_bgr[y : min(h, y + patch_size), x : min(w, x + patch_size)]
                th, tw = tile.shape[:2]
                t_mask, _, t_boxes, t_confs = self._predict_standard(yolo, tile, device_str, conf_threshold)
                combined[y : y + th, x : x + tw] = np.maximum(combined[y : y + th, x : x + tw], t_mask)
                for bx, cf in zip(t_boxes, t_confs):
                    bboxes.append([bx[0] + x, bx[1] + y, bx[2] + x, bx[3] + y])
                    confs.append(cf)
        return combined, [], bboxes, confs
