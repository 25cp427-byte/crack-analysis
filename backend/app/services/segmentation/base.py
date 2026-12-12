from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np


@dataclass
class SegmentationResult:
    binary_mask: np.ndarray  # uint8 (H, W) with values {0, 255}
    probability_map: Optional[np.ndarray]  # float32 (H, W) in [0, 1] or None
    instance_masks: List[np.ndarray] = field(default_factory=list)
    bboxes: List[List[float]] = field(default_factory=list)  # [[x1, y1, x2, y2], ...]
    confidences: List[float] = field(default_factory=list)
    model_name: str = ""
    model_version: str = ""
    device_used: str = "cpu"
    analysis_mode: str = "standard"
    inference_duration_ms: float = 0.0
    image_width: int = 0
    image_height: int = 0
    confidence_available: bool = False
    mean_confidence: Optional[float] = None
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    review_mask: Optional[np.ndarray] = None


class BaseCrackSegmentor(ABC):
    model_id: str
    display_name: str
    version: str

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if verified crack-specific weights exist on disk."""

    @abstractmethod
    def status_info(self) -> Dict[str, Any]:
        """Return model readiness, weight path, device info, and license notes."""

    @abstractmethod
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
        """Run crack segmentation on a BGR image."""
