from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings
from app.database.models import Base, ApplicationSetting, InspectionClassificationRule

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


DEFAULT_SETTINGS = {
    "default_model": settings.DEFAULT_MODEL,
    "device_mode": settings.DEFAULT_DEVICE,
    "confidence_threshold": 0.25,
    "segmentation_threshold": 0.50,
    "analysis_mode": "standard",
    "patch_size": settings.DEFAULT_PATCH_SIZE,
    "patch_overlap": settings.DEFAULT_PATCH_OVERLAP,
    "default_reference_size_mm": settings.DEFAULT_REFERENCE_SIZE_MM,
    "measurement_precision": 2,
    "report_organization": "CrackSHM Structural Inspection Lab",
    "default_inspector_name": "Structural Inspector",
    "image_retention_days": 365,
    "quality_thresholds": {
        "min_blur_laplacian": 60.0,
        "min_brightness": 45.0,
        "max_brightness": 215.0,
        "min_contrast_rms": 22.0,
        "min_resolution_px": 480,
    },
}

DEFAULT_PRIORITY_RULES = {
    "disclaimer": (
        "Configurable educational screening rules for university engineering demonstration. "
        "These thresholds are NOT certified structural safety standards (e.g., ACI 224R / Eurocode 2) "
        "and must be adapted by a qualified structural engineer for the specific structure and exposure class."
    ),
    "low_max_width_mm": 0.30,
    "moderate_max_width_mm": 1.00,
    "moderate_max_length_mm": 300.0,
    "high_min_width_mm": 1.00,
    "branching_escalation_count": 3,
    "min_reliable_width_px": 2.0,
    "require_calibration_for_priority": True,
    "require_acceptable_quality": False,
}


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    settings.ensure_directories()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for key, value in DEFAULT_SETTINGS.items():
            existing = db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first()
            if not existing:
                db.add(ApplicationSetting(key=key, value_json=value))
        rule = (
            db.query(InspectionClassificationRule)
            .filter(InspectionClassificationRule.name == "default_educational_screening")
            .first()
        )
        if not rule:
            db.add(
                InspectionClassificationRule(
                    name="default_educational_screening",
                    description=DEFAULT_PRIORITY_RULES["disclaimer"],
                    is_active=True,
                    rules_json=DEFAULT_PRIORITY_RULES,
                )
            )
        db.commit()
    finally:
        db.close()
