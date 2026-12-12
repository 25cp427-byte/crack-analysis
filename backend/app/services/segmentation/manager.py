import json
from typing import Any, Dict
import numpy as np
import torch

from app.services.segmentation.base import BaseCrackSegmentor, SegmentationResult
from app.services.segmentation.segformer_segmentor import SegFormerCrackSegmentor
from app.services.segmentation.yolo_segmentor import YOLOv8CrackSegmentor


class ValidationSnapshot(SegFormerCrackSegmentor):
    def __init__(self, manifest):
        self.stats = json.loads(manifest.read_text(encoding="utf8"))
        epoch = self.stats["epoch"]
        self.version = f"v1-epoch{epoch:03d}"
        self.model_id = f"crackshm_segformer_b0_v1_epoch{epoch:03d}"
        self.display_name = f"Custom model - CrackSHM SegFormer-B0 v1 (epoch {epoch})"
        self.default_threshold = self.stats["threshold"]
        super().__init__(manifest.parent / f"{self.model_id}.pth")

    def status_info(self):
        info = super().status_info()
        info.update(validation=self.stats, seg_threshold=self.default_threshold,
                    notes=("Synthetic evaluation complete. Field accuracy unverified." if self.stats.get("evaluation")
                           else "Prototype for visual review. Independent evaluation and field validation pending."))
        return info


class SegmentationManager:
    def __init__(self):
        self._models: Dict[str, BaseCrackSegmentor] = {
            "segformer_b0": SegFormerCrackSegmentor(),
            "yolov8_seg": YOLOv8CrackSegmentor(),
        }

        from app.core.config import settings
        for manifest in (settings.models_root / "segformer").glob("crackshm_segformer_b0_v1_epoch*.validation.json"):
            if manifest.name.endswith(("epoch006.validation.json", "epoch013.validation.json")):
                continue
            snapshot = ValidationSnapshot(manifest)
            self._models[snapshot.model_id] = snapshot

    def get_model(self, model_id: str) -> BaseCrackSegmentor:
        if model_id not in self._models:
            raise ValueError(f"Unsupported model '{model_id}'. Available: {list(self._models.keys())}")
        return self._models[model_id]

    def get_status(self) -> Dict[str, Any]:
        cuda_avail = torch.cuda.is_available()
        gpu_info = None
        if cuda_avail:
            props = torch.cuda.get_device_properties(0)
            gpu_info = {
                "name": props.name,
                "total_vram_mb": round(props.total_memory / (1024 * 1024), 1),
            }
        return {
            "cuda_available": cuda_avail,
            "gpu": gpu_info,
            "models": {k: m.status_info() for k, m in self._models.items()},
        }

    def predict(
        self,
        model_id: str,
        image_bgr: np.ndarray,
        analysis_mode: str = "standard",
        device_mode: str = "auto",
        conf_threshold: float = 0.25,
        seg_threshold: float = 0.50,
        patch_size: int = 512,
        patch_overlap: float = 0.25,
    ) -> SegmentationResult:
        segmentor = self.get_model(model_id)
        return segmentor.predict(
            image_bgr=image_bgr,
            analysis_mode=analysis_mode,
            device_mode=device_mode,
            conf_threshold=conf_threshold,
            seg_threshold=seg_threshold,
            patch_size=patch_size,
            patch_overlap=patch_overlap,
        )


segmentation_manager = SegmentationManager()
