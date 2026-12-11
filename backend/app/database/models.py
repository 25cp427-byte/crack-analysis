from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Structure(Base):
    __tablename__ = "structures"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    project_name = Column(String(200), nullable=True)
    structure_type = Column(String(100), nullable=True)
    location = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    members = relationship("StructuralMember", back_populates="structure", cascade="all, delete-orphan")


class StructuralMember(Base):
    __tablename__ = "structural_members"

    id = Column(Integer, primary_key=True, index=True)
    structure_id = Column(Integer, ForeignKey("structures.id", ondelete="CASCADE"), nullable=False)
    member_code = Column(String(100), nullable=False, index=True)
    member_type = Column(String(100), nullable=False)
    material_type = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    structure = relationship("Structure", back_populates="members")
    inspections = relationship("Inspection", back_populates="member")


class Inspection(Base):
    __tablename__ = "inspections"

    id = Column(String(64), primary_key=True, index=True)
    structure_id = Column(Integer, ForeignKey("structures.id", ondelete="SET NULL"), nullable=True)
    member_id = Column(Integer, ForeignKey("structural_members.id", ondelete="SET NULL"), nullable=True)

    project_name = Column(String(200), nullable=False)
    building_name = Column(String(200), nullable=False, index=True)
    inspection_location = Column(String(255), nullable=False)
    member_code = Column(String(100), nullable=False, index=True)
    member_type = Column(String(100), nullable=False)
    inspector_name = Column(String(150), nullable=False, index=True)
    inspection_datetime = Column(DateTime(timezone=True), default=utcnow, index=True)
    material_type = Column(String(100), nullable=False, default="Reinforced Concrete")
    surface_condition = Column(String(120), nullable=False, default="Dry / Exposed")
    environmental_notes = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)

    status = Column(String(40), nullable=False, default="draft", index=True)
    priority = Column(String(40), nullable=False, default="Unclassified", index=True)
    requires_review = Column(Boolean, default=False)
    calibration_status = Column(String(40), nullable=False, default="uncalibrated", index=True)
    quality_warnings_json = Column(JSON, default=list)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    member = relationship("StructuralMember", back_populates="inspections")
    images = relationship("UploadedImage", back_populates="inspection", cascade="all, delete-orphan")
    calibrations = relationship("CalibrationRecord", back_populates="inspection", cascade="all, delete-orphan")
    jobs = relationship("AnalysisJob", back_populates="inspection", cascade="all, delete-orphan")
    versions = relationship("AnalysisVersion", back_populates="inspection", cascade="all, delete-orphan")
    reports = relationship("GeneratedReport", back_populates="inspection", cascade="all, delete-orphan")


class UploadedImage(Base):
    __tablename__ = "uploaded_images"

    id = Column(Integer, primary_key=True, index=True)
    inspection_id = Column(String(64), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(500), nullable=False)
    thumbnail_path = Column(String(500), nullable=True)
    processed_path = Column(String(500), nullable=True)
    width_px = Column(Integer, nullable=False)
    height_px = Column(Integer, nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    mime_type = Column(String(64), nullable=False)
    exif_orientation = Column(Integer, nullable=True)
    quality_status = Column(String(40), nullable=False, default="unchecked")
    quality_metrics_json = Column(JSON, default=dict)
    quality_warnings_json = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    inspection = relationship("Inspection", back_populates="images")


class CalibrationRecord(Base):
    __tablename__ = "calibration_records"

    id = Column(Integer, primary_key=True, index=True)
    inspection_id = Column(String(64), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True)
    mode = Column(String(40), nullable=False)  # automatic_qr | manual_two_point | manual_four_point | uncalibrated
    status = Column(String(40), nullable=False)  # calibrated | uncalibrated | failed
    reference_size_mm = Column(Float, nullable=True)
    reference_px_distance = Column(Float, nullable=True)
    scale_mm_per_px = Column(Float, nullable=True)
    marker_corners_json = Column(JSON, nullable=True)
    perspective_applied = Column(Boolean, default=False)
    rectified_image_path = Column(String(500), nullable=True)
    rectified_width_px = Column(Integer, nullable=True)
    rectified_height_px = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    limitations = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    inspection = relationship("Inspection", back_populates="calibrations")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id = Column(String(64), primary_key=True, index=True)
    inspection_id = Column(String(64), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="queued")  # queued | running | completed | failed
    stage = Column(String(120), nullable=False, default="Queued")
    progress_pct = Column(Integer, nullable=False, default=0)
    model_name = Column(String(64), nullable=False)
    device_used = Column(String(32), nullable=True)
    analysis_mode = Column(String(32), nullable=False, default="standard")
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    inspection = relationship("Inspection", back_populates="jobs")


class AnalysisVersion(Base):
    __tablename__ = "analysis_versions"

    id = Column(Integer, primary_key=True, index=True)
    inspection_id = Column(String(64), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False, default=1)
    source_type = Column(String(40), nullable=False, default="ai_initial")
    model_name = Column(String(64), nullable=False)
    model_version = Column(String(64), nullable=False)
    device_used = Column(String(32), nullable=False)
    analysis_mode = Column(String(32), nullable=False, default="standard")
    inference_duration_ms = Column(Float, nullable=False, default=0.0)
    confidence_available = Column(Boolean, default=False)
    mean_confidence = Column(Float, nullable=True)

    crack_count = Column(Integer, nullable=False, default=0)
    network_count = Column(Integer, nullable=False, default=0)

    min_width_px = Column(Float, nullable=True)
    max_width_px = Column(Float, nullable=True)
    avg_width_px = Column(Float, nullable=True)
    median_width_px = Column(Float, nullable=True)
    total_length_px = Column(Float, nullable=False, default=0.0)
    total_area_px = Column(Integer, nullable=False, default=0)

    min_width_mm = Column(Float, nullable=True)
    max_width_mm = Column(Float, nullable=True)
    avg_width_mm = Column(Float, nullable=True)
    median_width_mm = Column(Float, nullable=True)
    total_length_mm = Column(Float, nullable=True)
    total_area_mm2 = Column(Float, nullable=True)

    crack_coverage_pct = Column(Float, nullable=False, default=0.0)
    dominant_angle_deg = Column(Float, nullable=True)
    geometric_pattern = Column(String(80), nullable=False, default="None detected")
    inspection_priority = Column(String(40), nullable=False, default="Unclassified")

    scale_mm_per_px = Column(Float, nullable=True)
    calibration_mode = Column(String(40), nullable=False, default="uncalibrated")
    is_calibrated = Column(Boolean, default=False)

    rule_snapshot_json = Column(JSON, default=dict)
    preprocessing_params_json = Column(JSON, default=dict)
    warnings_json = Column(JSON, default=list)

    is_manually_corrected = Column(Boolean, default=False)
    corrected_at = Column(DateTime(timezone=True), nullable=True)

    source_image_path = Column(String(500), nullable=True)
    overlay_path = Column(String(500), nullable=True)
    width_heatmap_path = Column(String(500), nullable=True)
    skeleton_vis_path = Column(String(500), nullable=True)
    branch_vis_path = Column(String(500), nullable=True)
    bbox_vis_path = Column(String(500), nullable=True)

    is_current = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    inspection = relationship("Inspection", back_populates="versions")
    masks = relationship("SegmentationMask", back_populates="version", cascade="all, delete-orphan")
    cracks = relationship("CrackMeasurement", back_populates="version", cascade="all, delete-orphan")


class SegmentationMask(Base):
    __tablename__ = "segmentation_masks"

    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("analysis_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_ai_mask_path = Column(String(500), nullable=False)
    refined_mask_path = Column(String(500), nullable=False)
    corrected_mask_path = Column(String(500), nullable=True)
    skeleton_mask_path = Column(String(500), nullable=False)
    roi_polygon_json = Column(JSON, nullable=True)
    width_px = Column(Integer, nullable=False)
    height_px = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    version = relationship("AnalysisVersion", back_populates="masks")


class CrackMeasurement(Base):
    __tablename__ = "crack_measurements"

    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("analysis_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    crack_label = Column(String(32), nullable=False)
    component_index = Column(Integer, nullable=False)

    min_width_px = Column(Float, nullable=True)
    max_width_px = Column(Float, nullable=True)
    avg_width_px = Column(Float, nullable=True)
    median_width_px = Column(Float, nullable=True)

    min_width_mm = Column(Float, nullable=True)
    max_width_mm = Column(Float, nullable=True)
    avg_width_mm = Column(Float, nullable=True)
    median_width_mm = Column(Float, nullable=True)

    length_px = Column(Float, nullable=False, default=0.0)
    length_mm = Column(Float, nullable=True)
    area_px = Column(Integer, nullable=False, default=0)
    area_mm2 = Column(Float, nullable=True)

    orientation_deg = Column(Float, nullable=True)
    orientation_class = Column(String(40), nullable=False, default="Unclassified")
    geometric_pattern = Column(String(60), nullable=False, default="Linear")

    endpoint_count = Column(Integer, nullable=False, default=0)
    junction_count = Column(Integer, nullable=False, default=0)
    branch_count = Column(Integer, nullable=False, default=0)

    confidence = Column(Float, nullable=True)
    bbox_json = Column(JSON, default=list)  # [x, y, w, h]
    centroid_json = Column(JSON, default=list)  # [x, y]
    priority = Column(String(40), nullable=False, default="Unclassified")
    warnings_json = Column(JSON, default=list)
    width_profile_json = Column(JSON, default=list)

    version = relationship("AnalysisVersion", back_populates="cracks")


class InspectionClassificationRule(Base):
    __tablename__ = "inspection_classification_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    rules_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class HistoricalComparison(Base):
    __tablename__ = "historical_comparisons"

    id = Column(Integer, primary_key=True, index=True)
    member_code = Column(String(100), nullable=False, index=True)
    base_inspection_id = Column(String(64), nullable=False)
    target_inspection_id = Column(String(64), nullable=False)
    alignment_method = Column(String(80), nullable=True)
    alignment_score = Column(Float, nullable=True)
    comparable = Column(Boolean, default=False)
    width_delta_mm = Column(Float, nullable=True)
    length_delta_mm = Column(Float, nullable=True)
    area_delta_mm2 = Column(Float, nullable=True)
    coverage_delta_pct = Column(Float, nullable=True)
    trend_status = Column(String(80), nullable=False)
    summary_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(String(64), primary_key=True, index=True)
    inspection_id = Column(String(64), ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True)
    version_id = Column(Integer, nullable=True)
    report_type = Column(String(32), nullable=False, default="pdf")
    file_path = Column(String(500), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    inspection = relationship("Inspection", back_populates="reports")


class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
