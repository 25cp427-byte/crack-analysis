from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class InspectionCreate(BaseModel):
    project_name: str = Field(..., min_length=1, max_length=200)
    building_name: str = Field(..., min_length=1, max_length=200)
    inspection_location: str = Field(..., min_length=1, max_length=255)
    member_code: str = Field(..., min_length=1, max_length=100)
    member_type: str = Field(..., min_length=1, max_length=100)
    inspector_name: str = Field(..., min_length=1, max_length=150)
    inspection_datetime: Optional[datetime] = None
    material_type: str = "Reinforced Concrete"
    surface_condition: str = "Dry / Exposed"
    environmental_notes: Optional[str] = None
    notes: Optional[str] = None


class InspectionUpdate(BaseModel):
    project_name: Optional[str] = None
    building_name: Optional[str] = None
    inspection_location: Optional[str] = None
    member_code: Optional[str] = None
    member_type: Optional[str] = None
    inspector_name: Optional[str] = None
    material_type: Optional[str] = None
    surface_condition: Optional[str] = None
    environmental_notes: Optional[str] = None
    notes: Optional[str] = None


class AutomaticCalibrationRequest(BaseModel):
    inspection_id: str
    reference_size_mm: float = Field(50.0, gt=0.1, le=5000.0)
    manual_corners: Optional[List[List[float]]] = None


class ManualCalibrationRequest(BaseModel):
    inspection_id: str
    mode: str = "manual_two_point"  # manual_two_point | manual_four_point | uncalibrated
    reference_size_mm: float = Field(50.0, gt=0.1, le=5000.0)
    height_mm: Optional[float] = Field(None, gt=0.1, le=5000.0)
    points: Optional[List[List[float]]] = None
    notes: Optional[str] = None


class AnalyseRequest(BaseModel):
    model_name: Optional[str] = None
    analysis_mode: Optional[str] = None  # standard | high_detail
    device_mode: Optional[str] = None  # auto | cuda | cpu
    conf_threshold: Optional[float] = Field(None, ge=0.05, le=0.95)
    seg_threshold: Optional[float] = Field(None, ge=0.05, le=0.95)
    patch_size: Optional[int] = Field(None, ge=256, le=1280)
    patch_overlap: Optional[float] = Field(None, ge=0.0, le=0.6)
    roi_polygon: Optional[List[List[float]]] = None


class ScaleReference(BaseModel):
    points: List[tuple[float, float]] = Field(min_length=2, max_length=2)
    distance_mm: float = Field(gt=0, allow_inf_nan=False)


class MaskUpdateRequest(BaseModel):
    reference: Optional[ScaleReference] = None
    base_version_id: Optional[int] = Field(None, gt=0)
    mask_png_base64: str
    roi_polygon: Optional[List[List[float]]] = None


class RecalculateRequest(BaseModel):
    roi_polygon: Optional[List[List[float]]] = None


class CompareRequest(BaseModel):
    inspection_ids: List[str] = Field(..., min_length=2)


class SettingsUpdateRequest(BaseModel):
    settings: Dict[str, Any]
    priority_rules: Optional[Dict[str, Any]] = None
