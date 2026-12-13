import base64
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid
import cv2
import numpy as np
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, Response
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.references_data import MODULE_MAPPING, REPOSITORY_REFERENCES
from app.core.config import settings
from app.core.security import ALLOWED_IMAGE_EXTENSIONS, safe_resolve_path, sanitize_filename
from app.database.models import (
    AnalysisJob,
    AnalysisVersion,
    ApplicationSetting,
    CalibrationRecord,
    CrackMeasurement,
    GeneratedReport,
    HistoricalComparison,
    Inspection,
    InspectionClassificationRule,
    SegmentationMask,
    StructuralMember,
    Structure,
    UploadedImage,
)
from app.database.session import DEFAULT_PRIORITY_RULES, DEFAULT_SETTINGS, get_db
from app.schemas.inspection import (
    AnalyseRequest,
    AutomaticCalibrationRequest,
    CompareRequest,
    InspectionCreate,
    InspectionUpdate,
    ManualCalibrationRequest,
    MaskUpdateRequest,
    RecalculateRequest,
    SettingsUpdateRequest,
)
from app.services.calibration.calibrator import (
    calibrate_automatic_qr,
    calibrate_manual_four_point,
    calibrate_manual_two_point,
    generate_printable_aruco_sheet_pdf,
    generate_printable_qr_marker,
)
from app.services.comparison.comparator import compare_inspection_versions
from app.services.image_processing.quality import (
    assess_image_quality,
    create_thumbnail,
    load_and_orient_image,
)
from app.services.pipeline import (
    _load_runtime_settings,
    execute_analysis_job,
    recalculate_from_corrected_mask,
)
from app.services.reporting.exporters import (
    build_inspection_json,
    build_measurements_csv,
    export_skeleton_dxf,
)
from app.services.reporting.pdf_report import generate_inspection_pdf
from app.services.segmentation.manager import segmentation_manager

router = APIRouter(prefix="/api")


def _serialize_inspection(insp: Inspection, db: Session) -> Dict[str, Any]:
    img = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == insp.id)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    cal = (
        db.query(CalibrationRecord)
        .filter(CalibrationRecord.inspection_id == insp.id)
        .order_by(CalibrationRecord.id.desc())
        .first()
    )
    cur_ver = (
        db.query(AnalysisVersion)
        .filter(AnalysisVersion.inspection_id == insp.id, AnalysisVersion.is_current == True)
        .first()
    )
    return {
        "id": insp.id,
        "project_name": insp.project_name,
        "building_name": insp.building_name,
        "inspection_location": insp.inspection_location,
        "member_code": insp.member_code,
        "member_type": insp.member_type,
        "inspector_name": insp.inspector_name,
        "inspection_datetime": insp.inspection_datetime.isoformat() if insp.inspection_datetime else None,
        "material_type": insp.material_type,
        "surface_condition": insp.surface_condition,
        "environmental_notes": insp.environmental_notes,
        "notes": insp.notes,
        "status": insp.status,
        "priority": insp.priority,
        "requires_review": insp.requires_review,
        "calibration_status": insp.calibration_status,
        "quality_warnings": insp.quality_warnings_json or [],
        "created_at": insp.created_at.isoformat() if insp.created_at else None,
        "updated_at": insp.updated_at.isoformat() if insp.updated_at else None,
        "image": {
            "id": img.id,
            "original_filename": img.original_filename,
            "width_px": img.width_px,
            "height_px": img.height_px,
            "file_size_bytes": img.file_size_bytes,
            "quality_status": img.quality_status,
            "quality_metrics": img.quality_metrics_json,
            "quality_warnings": img.quality_warnings_json,
            "thumbnail_url": f"/api/inspections/{insp.id}/image/thumbnail",
            "original_url": f"/api/inspections/{insp.id}/image/original",
        }
        if img
        else None,
        "calibration": {
            "id": cal.id,
            "mode": cal.mode,
            "status": cal.status,
            "reference_size_mm": cal.reference_size_mm,
            "reference_px_distance": cal.reference_px_distance,
            "scale_mm_per_px": cal.scale_mm_per_px,
            "marker_corners": cal.marker_corners_json,
            "perspective_applied": cal.perspective_applied,
            "rectified_width_px": cal.rectified_width_px,
            "rectified_height_px": cal.rectified_height_px,
            "notes": cal.notes,
            "limitations": cal.limitations,
            "rectified_url": f"/api/inspections/{insp.id}/image/rectified"
            if cal and cal.rectified_image_path
            else None,
        }
        if cal
        else None,
        "current_version": {
            "id": cur_ver.id,
            "version_number": cur_ver.version_number,
            "source_type": cur_ver.source_type,
            "model_name": cur_ver.model_name,
            "model_version": cur_ver.model_version,
            "device_used": cur_ver.device_used,
            "analysis_mode": cur_ver.analysis_mode,
            "inference_duration_ms": cur_ver.inference_duration_ms,
            "crack_count": cur_ver.crack_count,
            "max_width_mm": cur_ver.max_width_mm,
            "avg_width_mm": cur_ver.avg_width_mm,
            "total_length_mm": cur_ver.total_length_mm,
            "total_area_mm2": cur_ver.total_area_mm2,
            "max_width_px": cur_ver.max_width_px,
            "avg_width_px": cur_ver.avg_width_px,
            "total_length_px": cur_ver.total_length_px,
            "total_area_px": cur_ver.total_area_px,
            "crack_coverage_pct": cur_ver.crack_coverage_pct,
            "dominant_angle_deg": cur_ver.dominant_angle_deg,
            "geometric_pattern": cur_ver.geometric_pattern,
            "inspection_priority": cur_ver.inspection_priority,
            "is_calibrated": cur_ver.is_calibrated,
            "is_manually_corrected": cur_ver.is_manually_corrected,
            "created_at": cur_ver.created_at.isoformat() if cur_ver.created_at else None,
        }
        if cur_ver
        else None,
    }


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.query(ApplicationSetting).limit(1).all()
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "database": "connected" if db_ok else "error",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/models/status")
def models_status():
    return segmentation_manager.get_status()


@router.post("/inspections", status_code=status.HTTP_201_CREATED)
def create_inspection(payload: InspectionCreate, db: Session = Depends(get_db)):
    structure = (
        db.query(Structure).filter(Structure.name == payload.building_name.strip()).first()
    )
    if not structure:
        structure = Structure(
            name=payload.building_name.strip(),
            project_name=payload.project_name.strip(),
            location=payload.inspection_location.strip(),
        )
        db.add(structure)
        db.flush()

    member = (
        db.query(StructuralMember)
        .filter(
            StructuralMember.structure_id == structure.id,
            StructuralMember.member_code == payload.member_code.strip(),
        )
        .first()
    )
    if not member:
        member = StructuralMember(
            structure_id=structure.id,
            member_code=payload.member_code.strip(),
            member_type=payload.member_type.strip(),
            material_type=payload.material_type.strip(),
        )
        db.add(member)
        db.flush()

    insp_id = f"INS-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    insp = Inspection(
        id=insp_id,
        structure_id=structure.id,
        member_id=member.id,
        project_name=payload.project_name.strip(),
        building_name=payload.building_name.strip(),
        inspection_location=payload.inspection_location.strip(),
        member_code=payload.member_code.strip(),
        member_type=payload.member_type.strip(),
        inspector_name=payload.inspector_name.strip(),
        inspection_datetime=payload.inspection_datetime or datetime.now(timezone.utc),
        material_type=payload.material_type,
        surface_condition=payload.surface_condition,
        environmental_notes=payload.environmental_notes,
        notes=payload.notes,
        status="draft",
        priority="Unclassified",
        calibration_status="uncalibrated",
    )
    db.add(insp)
    db.commit()
    db.refresh(insp)
    return _serialize_inspection(insp, db)


@router.post("/images/upload")
async def upload_inspection_image(
    inspection_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image format. Accepted formats: JPG, JPEG, PNG, WEBP.",
        )

    raw_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds maximum allowed size ({settings.MAX_UPLOAD_MB} MB).",
        )

    safe_name = sanitize_filename(file.filename or f"capture{ext}")
    orig_path = safe_resolve_path(settings.storage_root / "originals", safe_name)
    orig_path.write_bytes(raw_bytes)

    try:
        oriented_bgr, w, h, exif_orient = load_and_orient_image(orig_path)
    except Exception:
        orig_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file.")

    # Save oriented full-resolution working image (lossless PNG if rotated, else copy/PNG)
    oriented_path = settings.storage_root / "processed" / f"{Path(safe_name).stem}_oriented.png"
    cv2.imwrite(str(oriented_path), oriented_bgr)

    thumb_path = settings.storage_root / "thumbnails" / f"{Path(safe_name).stem}_thumb.jpg"
    create_thumbnail(oriented_bgr, thumb_path)

    cfg = _load_runtime_settings(db)
    quality = assess_image_quality(oriented_bgr, cfg.get("quality_thresholds"))

    img_rec = UploadedImage(
        inspection_id=inspection_id,
        original_filename=file.filename or safe_name,
        stored_path=str(orig_path),
        thumbnail_path=str(thumb_path),
        processed_path=str(oriented_path),
        width_px=w,
        height_px=h,
        file_size_bytes=len(raw_bytes),
        mime_type=file.content_type or f"image/{ext.lstrip('.')}",
        exif_orientation=exif_orient,
        quality_status=quality["status"],
        quality_metrics_json=quality["metrics"],
        quality_warnings_json=quality["warnings"],
    )
    db.add(img_rec)
    insp.quality_warnings_json = quality["warnings"]
    insp.calibration_status = "uncalibrated"
    insp.status = "image_uploaded"
    db.commit()
    db.refresh(img_rec)

    return {
        "image_id": img_rec.id,
        "inspection_id": inspection_id,
        "original_filename": img_rec.original_filename,
        "width_px": w,
        "height_px": h,
        "file_size_bytes": len(raw_bytes),
        "exif_orientation": exif_orient,
        "thumbnail_url": f"/api/inspections/{inspection_id}/image/thumbnail",
        "original_url": f"/api/inspections/{inspection_id}/image/original",
        "quality": quality,
    }


@router.post("/images/quality-check")
def check_image_quality(inspection_id: str = Form(...), db: Session = Depends(get_db)):
    img_rec = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == inspection_id)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    if not img_rec:
        raise HTTPException(status_code=404, detail="No uploaded image found for inspection.")

    bgr, _, _, _ = load_and_orient_image(img_rec.processed_path or img_rec.stored_path)
    cfg = _load_runtime_settings(db)
    quality = assess_image_quality(bgr, cfg.get("quality_thresholds"))
    img_rec.quality_status = quality["status"]
    img_rec.quality_metrics_json = quality["metrics"]
    img_rec.quality_warnings_json = quality["warnings"]
    db.commit()
    return quality


@router.get("/calibration/printable-marker")
def download_printable_marker(
    size_mm: float = Query(50.0, gt=10.0, le=300.0),
    marker_type: str = Query("aruco"),
    format: str = Query("pdf"),
):
    sz_int = int(round(size_mm))
    if format.lower() == "pdf" and marker_type.lower() == "aruco":
        out = settings.storage_root / "reports" / f"crackshm_aruco_4x4_{sz_int}mm.pdf"
        generate_printable_aruco_sheet_pdf(out, size_mm=size_mm)
        return FileResponse(
            path=str(out),
            media_type="application/pdf",
            filename=f"CrackSHM_ArUco_DICT4X4_{sz_int}mm.pdf",
        )
    out = settings.storage_root / "reports" / f"crackshm_{marker_type}_{sz_int}mm.png"
    generate_printable_qr_marker(out, size_mm=size_mm, marker_type=marker_type.lower())
    return FileResponse(
        path=str(out),
        media_type="image/png",
        filename=f"CrackSHM_Calibration_{marker_type.upper()}_{sz_int}mm.png",
    )


@router.post("/calibration/automatic")
def automatic_qr_calibration(payload: AutomaticCalibrationRequest, db: Session = Depends(get_db)):
    insp = db.query(Inspection).filter(Inspection.id == payload.inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    img_rec = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == payload.inspection_id)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    if not img_rec:
        raise HTTPException(status_code=400, detail="Upload an image before calibration.")

    bgr = cv2.imread(img_rec.processed_path or img_rec.stored_path, cv2.IMREAD_COLOR)
    rect_path = (
        settings.storage_root
        / "processed"
        / f"{payload.inspection_id}_rectified_{uuid.uuid4().hex[:6]}.png"
    )
    res = calibrate_automatic_qr(
        bgr,
        reference_size_mm=payload.reference_size_mm,
        output_rectified_path=rect_path,
        manual_corners=payload.manual_corners,
    )
    if res["status"] != "calibrated":
        raise HTTPException(status_code=422, detail=res.get("error", "QR calibration failed."))

    rec = CalibrationRecord(
        inspection_id=payload.inspection_id,
        mode="automatic_qr",
        status="calibrated",
        reference_size_mm=res["reference_size_mm"],
        reference_px_distance=res["reference_px_distance"],
        scale_mm_per_px=res["scale_mm_per_px"],
        marker_corners_json=res["marker_corners"],
        perspective_applied=res["perspective_applied"],
        rectified_image_path=res["rectified_image_path"],
        rectified_width_px=res["rectified_width_px"],
        rectified_height_px=res["rectified_height_px"],
        notes=res["notes"],
        limitations=res["limitations"],
    )
    db.add(rec)
    insp.calibration_status = "calibrated"
    db.commit()
    db.refresh(rec)

    return {
        **res,
        "calibration_id": rec.id,
        "rectified_url": f"/api/inspections/{payload.inspection_id}/image/rectified",
    }


@router.post("/calibration/manual")
def manual_calibration(payload: ManualCalibrationRequest, db: Session = Depends(get_db)):
    insp = db.query(Inspection).filter(Inspection.id == payload.inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    img_rec = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == payload.inspection_id)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    if not img_rec:
        raise HTTPException(status_code=400, detail="Upload an image before calibration.")

    bgr = cv2.imread(img_rec.processed_path or img_rec.stored_path, cv2.IMREAD_COLOR)

    if payload.mode == "uncalibrated":
        rec = CalibrationRecord(
            inspection_id=payload.inspection_id,
            mode="uncalibrated",
            status="uncalibrated",
            reference_size_mm=None,
            reference_px_distance=None,
            scale_mm_per_px=None,
            perspective_applied=False,
            notes=payload.notes or "Uncalibrated mode selected by user.",
            limitations="Physical measurements (mm / mm²) unavailable without physical scale calibration.",
        )
        db.add(rec)
        insp.calibration_status = "uncalibrated"
        db.commit()
        return {"calibration_id": rec.id, "mode": "uncalibrated", "status": "uncalibrated"}

    if payload.mode == "manual_two_point":
        if not payload.points or len(payload.points) != 2:
            raise HTTPException(status_code=400, detail="Two reference points are required.")
        try:
            res = calibrate_manual_two_point(
                bgr,
                (float(payload.points[0][0]), float(payload.points[0][1])),
                (float(payload.points[1][0]), float(payload.points[1][1])),
                payload.reference_size_mm,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    elif payload.mode == "manual_four_point":
        if not payload.points or len(payload.points) != 4:
            raise HTTPException(status_code=400, detail="Four ordered rectangular reference corners are required.")
        rect_path = (
            settings.storage_root
            / "processed"
            / f"{payload.inspection_id}_rect4_{uuid.uuid4().hex[:6]}.png"
        )
        try:
            res = calibrate_manual_four_point(
                bgr,
                payload.points,
                width_mm=payload.reference_size_mm,
                height_mm=payload.height_mm or payload.reference_size_mm,
                output_rectified_path=rect_path,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported calibration mode: {payload.mode}")

    rec = CalibrationRecord(
        inspection_id=payload.inspection_id,
        mode=res["mode"],
        status=res["status"],
        reference_size_mm=res["reference_size_mm"],
        reference_px_distance=res["reference_px_distance"],
        scale_mm_per_px=res["scale_mm_per_px"],
        marker_corners_json=res["marker_corners"],
        perspective_applied=res["perspective_applied"],
        rectified_image_path=res.get("rectified_image_path"),
        rectified_width_px=res.get("rectified_width_px"),
        rectified_height_px=res.get("rectified_height_px"),
        notes=payload.notes or res["notes"],
        limitations=res["limitations"],
    )
    db.add(rec)
    insp.calibration_status = "calibrated"
    db.commit()
    db.refresh(rec)

    return {
        **res,
        "calibration_id": rec.id,
        "rectified_url": f"/api/inspections/{payload.inspection_id}/image/rectified"
        if rec.rectified_image_path
        else None,
    }


@router.post("/inspections/{inspection_id}/analyse", status_code=status.HTTP_202_ACCEPTED)
def start_analysis(
    inspection_id: str,
    payload: AnalyseRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    img_rec = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == inspection_id)
        .first()
    )
    if not img_rec:
        raise HTTPException(status_code=400, detail="Upload an image before starting analysis.")

    cfg = _load_runtime_settings(db)
    model_name = payload.model_name or cfg.get("default_model", "segformer_b0")
    try:
        segmentor = segmentation_manager.get_model(model_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not segmentor.is_available():
        raise HTTPException(
            status_code=422,
            detail=f"Model '{model_name}' weights are missing on disk. Check /api/models/status or docs/MODEL_SETUP.md.",
        )

    analysis_mode = payload.analysis_mode or cfg.get("analysis_mode", "standard")
    if analysis_mode not in ("standard", "high_detail", "hairline"):
        raise HTTPException(status_code=422, detail="Unknown analysis mode.")
    if analysis_mode == "hairline" and model_name == "yolov8_seg":
        raise HTTPException(status_code=422, detail="Hairline review requires SegFormer.")
    device_mode = payload.device_mode or cfg.get("device_mode", "auto")
    conf_thresh = float(payload.conf_threshold if payload.conf_threshold is not None else cfg.get("confidence_threshold", 0.25))
    seg_thresh = float(payload.seg_threshold if payload.seg_threshold is not None else getattr(segmentor, "default_threshold", cfg.get("segmentation_threshold", 0.50)))
    patch_size = int(payload.patch_size if payload.patch_size is not None else cfg.get("patch_size", 512))
    patch_overlap = float(payload.patch_overlap if payload.patch_overlap is not None else cfg.get("patch_overlap", 0.25))

    job_id = f"JOB-{uuid.uuid4().hex[:10].upper()}"
    job = AnalysisJob(
        id=job_id,
        inspection_id=inspection_id,
        status="queued",
        stage="Queued for local AI segmentation",
        progress_pct=5,
        model_name=model_name,
        analysis_mode=analysis_mode,
    )
    db.add(job)
    insp.status = "processing"
    db.commit()

    background_tasks.add_task(
        execute_analysis_job,
        job_id,
        inspection_id,
        model_name,
        analysis_mode,
        device_mode,
        conf_thresh,
        seg_thresh,
        patch_size,
        patch_overlap,
        payload.roi_polygon,
    )
    return {
        "job_id": job_id,
        "inspection_id": inspection_id,
        "status": "queued",
        "model_name": model_name,
        "analysis_mode": analysis_mode,
    }


@router.get("/inspections/{inspection_id}/status")
def get_analysis_status(inspection_id: str, db: Session = Depends(get_db)):
    job = (
        db.query(AnalysisJob)
        .filter(AnalysisJob.inspection_id == inspection_id)
        .order_by(AnalysisJob.created_at.desc())
        .first()
    )
    if not job:
        insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if not insp:
            raise HTTPException(status_code=404, detail="Inspection not found.")
        return {"inspection_id": inspection_id, "status": insp.status, "stage": insp.status, "progress_pct": 0}
    return {
        "job_id": job.id,
        "inspection_id": inspection_id,
        "status": job.status,
        "stage": job.stage,
        "progress_pct": job.progress_pct,
        "model_name": job.model_name,
        "device_used": job.device_used,
        "analysis_mode": job.analysis_mode,
        "error_message": job.error_message,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


def _analysis_version(db: Session, inspection_id: str, version_id: Optional[int]):
    query = db.query(AnalysisVersion).filter(AnalysisVersion.inspection_id == inspection_id)
    if version_id is None:
        return query.filter(AnalysisVersion.is_current.is_(True)).first()
    selected = query.filter(AnalysisVersion.id == version_id).first()
    if selected is None:
        raise HTTPException(status_code=404, detail="Analysis version not found for this inspection.")
    return selected


@router.get("/inspections/{inspection_id}/subpixel-width")
def subpixel_width(inspection_id: str, x: int, y: int, version_id: Optional[int] = None,
                   db: Session = Depends(get_db)):
    """Experimental apparent width at a source-image pixel, including rectification if applied."""
    from app.services.measurement.subpixel import local_width
    ver = _analysis_version(db, inspection_id, version_id)
    if not ver:
        raise HTTPException(status_code=404, detail="No analysis available.")
    if not ver.is_calibrated or not ver.scale_mm_per_px:
        raise HTTPException(status_code=422, detail="Calibrate this version first.")
    rec = db.query(SegmentationMask).filter(SegmentationMask.version_id == ver.id).first()
    path = (rec.corrected_mask_path or rec.refined_mask_path) if rec else None
    mask = cv2.imread(path, cv2.IMREAD_GRAYSCALE) if path else None
    source = cv2.imread(ver.source_image_path) if ver.source_image_path else None
    if source is None or mask is None:
        raise HTTPException(status_code=404, detail="Missing source or mask.")
    try:
        return dict(version_id=ver.id, x=x, y=y, **local_width(source, mask, x, y, ver.scale_mm_per_px))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}/results")
def get_inspection_results(
    inspection_id: str,
    version_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")

    ver = _analysis_version(db, inspection_id, version_id)
    if not ver:
        return {
            "inspection": _serialize_inspection(insp, db),
            "version": None,
            "versions": [],
            "cracks": [],
            "visualizations": {},
        }

    all_versions = (
        db.query(AnalysisVersion)
        .filter(AnalysisVersion.inspection_id == inspection_id)
        .order_by(AnalysisVersion.version_number.desc())
        .all()
    )
    cracks = (
        db.query(CrackMeasurement)
        .filter(CrackMeasurement.version_id == ver.id)
        .order_by(CrackMeasurement.component_index.asc())
        .all()
    )
    mask_rec = db.query(SegmentationMask).filter(SegmentationMask.version_id == ver.id).first()

    vq = f"?version_id={ver.id}"
    return {
        "inspection": _serialize_inspection(insp, db),
        "version": {
            "id": ver.id,
            "version_number": ver.version_number,
            "source_type": ver.source_type,
            "model_name": ver.model_name,
            "model_version": ver.model_version,
            "device_used": ver.device_used,
            "analysis_mode": ver.analysis_mode,
            "inference_duration_ms": ver.inference_duration_ms,
            "confidence_available": ver.confidence_available,
            "mean_confidence": ver.mean_confidence,
            "crack_count": ver.crack_count,
            "network_count": ver.network_count,
            "min_width_px": ver.min_width_px,
            "max_width_px": ver.max_width_px,
            "avg_width_px": ver.avg_width_px,
            "median_width_px": ver.median_width_px,
            "total_length_px": ver.total_length_px,
            "total_area_px": ver.total_area_px,
            "min_width_mm": ver.min_width_mm,
            "max_width_mm": ver.max_width_mm,
            "avg_width_mm": ver.avg_width_mm,
            "median_width_mm": ver.median_width_mm,
            "total_length_mm": ver.total_length_mm,
            "total_area_mm2": ver.total_area_mm2,
            "crack_coverage_pct": ver.crack_coverage_pct,
            "dominant_angle_deg": ver.dominant_angle_deg,
            "geometric_pattern": ver.geometric_pattern,
            "inspection_priority": ver.inspection_priority,
            "scale_mm_per_px": ver.scale_mm_per_px,
            "calibration_mode": ver.calibration_mode,
            "is_calibrated": ver.is_calibrated,
            "crack_depth": "Unavailable (single RGB photograph)",
            "rule_snapshot": ver.rule_snapshot_json or {},
            "preprocessing_params": ver.preprocessing_params_json or {},
            "warnings": ver.warnings_json or [],
            "is_manually_corrected": ver.is_manually_corrected,
            "corrected_at": ver.corrected_at.isoformat() if ver.corrected_at else None,
            "created_at": ver.created_at.isoformat() if ver.created_at else None,
            "width_px": mask_rec.width_px if mask_rec else None,
            "height_px": mask_rec.height_px if mask_rec else None,
            "roi_polygon": mask_rec.roi_polygon_json if mask_rec else None,
        },
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "source_type": v.source_type,
                "is_manually_corrected": v.is_manually_corrected,
                "is_current": v.is_current,
                "inspection_priority": v.inspection_priority,
                "crack_count": v.crack_count,
                "max_width_mm": v.max_width_mm,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in all_versions
        ],
        "cracks": [
            {
                "id": c.id,
                "crack_label": c.crack_label,
                "component_index": c.component_index,
                "min_width_px": c.min_width_px,
                "max_width_px": c.max_width_px,
                "avg_width_px": c.avg_width_px,
                "median_width_px": c.median_width_px,
                "min_width_mm": c.min_width_mm,
                "max_width_mm": c.max_width_mm,
                "avg_width_mm": c.avg_width_mm,
                "median_width_mm": c.median_width_mm,
                "length_px": c.length_px,
                "length_mm": c.length_mm,
                "area_px": c.area_px,
                "area_mm2": c.area_mm2,
                "orientation_deg": c.orientation_deg,
                "orientation_class": c.orientation_class,
                "geometric_pattern": c.geometric_pattern,
                "endpoint_count": c.endpoint_count,
                "junction_count": c.junction_count,
                "branch_count": c.branch_count,
                "confidence": c.confidence,
                "bbox": c.bbox_json,
                "centroid": c.centroid_json,
                "priority": c.priority,
                "warnings": c.warnings_json or [],
                "width_profile": c.width_profile_json or [],
            }
            for c in cracks
        ],
        "visualizations": {
            "source": f"/api/inspections/{inspection_id}/image/source{vq}",
            "original": f"/api/inspections/{inspection_id}/image/original",
            "hairline": f"/api/inspections/{inspection_id}/image/hairline{vq}"
            if "review_pixels" in (ver.preprocessing_params_json or {}) else None,
            "overlay": f"/api/inspections/{inspection_id}/image/overlay{vq}",
            "mask": f"/api/inspections/{inspection_id}/image/mask{vq}",
            "raw_mask": f"/api/inspections/{inspection_id}/image/raw_mask{vq}",
            "skeleton_mask": f"/api/inspections/{inspection_id}/image/skeleton_mask{vq}",
            "skeleton_vis": f"/api/inspections/{inspection_id}/image/skeleton_vis{vq}",
            "width_heatmap": f"/api/inspections/{inspection_id}/image/width_heatmap{vq}",
            "branch_vis": f"/api/inspections/{inspection_id}/image/branch_vis{vq}",
            "bbox_vis": f"/api/inspections/{inspection_id}/image/bbox_vis{vq}",
        },
    }


@router.put("/inspections/{inspection_id}/mask")
def update_manual_mask(
    inspection_id: str,
    payload: MaskUpdateRequest,
    db: Session = Depends(get_db),
):
    if payload.base_version_id is not None:
        current = _analysis_version(db, inspection_id, None)
        if current is None or current.id != payload.base_version_id:
            raise HTTPException(status_code=409, detail="The current version changed. Reload results before editing.")
    if payload.reference:
        if payload.base_version_id is None or current.is_calibrated:
            raise HTTPException(status_code=409, detail="Select the current uncalibrated version.")
        image = cv2.imread(current.source_image_path)
        if image is None:
            raise HTTPException(status_code=404, detail="Source image missing.")
        h, w = image.shape[:2]
        pts = payload.reference.points
        if any(not (0 <= x < w and 0 <= y < h) for x, y in pts):
            raise HTTPException(status_code=422, detail="Select both points inside the photograph.")
        try:
            scale = calibrate_manual_two_point(image, pts[0], pts[1], payload.reference.distance_mm)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        scale["marker_corners_json"] = scale.pop("marker_corners")
        db.add(CalibrationRecord(inspection_id=inspection_id, **scale))
        db.get(Inspection, inspection_id).calibration_status = "calibrated"
        db.flush()
        del image
    b64 = payload.mask_png_base64
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(b64)
        arr = np.frombuffer(raw, dtype=np.uint8)
        decoded = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    except Exception:
        decoded = None
    if decoded is None:
        raise HTTPException(status_code=400, detail="Invalid base64 mask PNG.")

    bin_mask = ((decoded > 127).astype(np.uint8)) * 255
    try:
        new_ver = recalculate_from_corrected_mask(
            db, inspection_id, bin_mask, roi_polygon=payload.roi_polygon
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return {
        "status": "updated",
        "inspection_id": inspection_id,
        "version_id": new_ver.id,
        "version_number": new_ver.version_number,
        "is_manually_corrected": new_ver.is_manually_corrected,
    }


@router.post("/inspections/{inspection_id}/recalculate")
def recalculate_inspection(
    inspection_id: str,
    payload: RecalculateRequest,
    db: Session = Depends(get_db),
):
    ver = (
        db.query(AnalysisVersion)
        .filter(AnalysisVersion.inspection_id == inspection_id, AnalysisVersion.is_current == True)
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="No analysis version available to recalculate.")
    mask_rec = db.query(SegmentationMask).filter(SegmentationMask.version_id == ver.id).first()
    if not mask_rec:
        raise HTTPException(status_code=404, detail="Segmentation mask not found.")

    mask_path = mask_rec.corrected_mask_path or mask_rec.refined_mask_path
    mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise HTTPException(status_code=500, detail="Could not read saved mask file.")

    new_ver = recalculate_from_corrected_mask(
        db,
        inspection_id,
        mask,
        roi_polygon=payload.roi_polygon if payload.roi_polygon is not None else mask_rec.roi_polygon_json,
    )
    return {
        "status": "recalculated",
        "version_id": new_ver.id,
        "version_number": new_ver.version_number,
    }


@router.get("/inspections")
def list_inspections(
    analyzed_only: bool = False,
    search: Optional[str] = Query(None),
    building: Optional[str] = Query(None),
    member_code: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    inspector: Optional[str] = Query(None),
    calibration_status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Inspection)
    if analyzed_only:
        q = q.filter(Inspection.id.in_(db.query(AnalysisVersion.inspection_id).filter(AnalysisVersion.is_current.is_(True))))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Inspection.id.ilike(like))
            | (Inspection.project_name.ilike(like))
            | (Inspection.building_name.ilike(like))
            | (Inspection.member_code.ilike(like))
            | (Inspection.inspector_name.ilike(like))
        )
    if building:
        q = q.filter(Inspection.building_name.ilike(f"%{building.strip()}%"))
    if member_code:
        q = q.filter(Inspection.member_code.ilike(f"%{member_code.strip()}%"))
    if priority:
        q = q.filter(Inspection.priority == priority)
    if inspector:
        q = q.filter(Inspection.inspector_name.ilike(f"%{inspector.strip()}%"))
    if calibration_status:
        q = q.filter(Inspection.calibration_status == calibration_status)

    total = q.count()
    items = (
        q.order_by(desc(Inspection.inspection_datetime), desc(Inspection.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_inspection(i, db) for i in items],
    }


@router.get("/inspections/{inspection_id}")
def get_inspection(inspection_id: str, db: Session = Depends(get_db)):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    return _serialize_inspection(insp, db)


@router.patch("/inspections/{inspection_id}")
def update_inspection(inspection_id: str, payload: InspectionUpdate, db: Session = Depends(get_db)):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(insp, field, val)
    db.commit()
    db.refresh(insp)
    return _serialize_inspection(insp, db)


@router.post("/inspections/{inspection_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_inspection(inspection_id: str, db: Session = Depends(get_db)):
    src = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    new_id = f"INS-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    dup = Inspection(
        id=new_id,
        structure_id=src.structure_id,
        member_id=src.member_id,
        project_name=src.project_name,
        building_name=src.building_name,
        inspection_location=src.inspection_location,
        member_code=src.member_code,
        member_type=src.member_type,
        inspector_name=src.inspector_name,
        inspection_datetime=datetime.now(timezone.utc),
        material_type=src.material_type,
        surface_condition=src.surface_condition,
        environmental_notes=src.environmental_notes,
        notes=src.notes,
        status="draft",
        priority="Unclassified",
        calibration_status="uncalibrated",
    )
    db.add(dup)
    db.commit()
    db.refresh(dup)
    return _serialize_inspection(dup, db)


@router.delete("/inspections/{inspection_id}")
def delete_inspection(inspection_id: str, db: Session = Depends(get_db)):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    db.delete(insp)
    db.commit()
    return {"deleted": True, "id": inspection_id}


@router.post("/inspections/compare")
def compare_inspections(payload: CompareRequest, db: Session = Depends(get_db)):
    inspections = (
        db.query(Inspection)
        .filter(Inspection.id.in_(payload.inspection_ids))
        .order_by(Inspection.inspection_datetime.asc())
        .all()
    )
    if len(inspections) < 2:
        raise HTTPException(status_code=404, detail="At least two valid inspections are required.")

    records = []
    for insp in inspections:
        ver = (
            db.query(AnalysisVersion)
            .filter(AnalysisVersion.inspection_id == insp.id, AnalysisVersion.is_current == True)
            .first()
        )
        if not ver:
            raise HTTPException(
                status_code=400,
                detail=f"Inspection {insp.id} has no completed analysis results.",
            )
        records.append((insp, ver))

    base_insp, base_ver = records[0]
    latest_insp, latest_ver = records[-1]
    comparison = compare_inspection_versions(base_insp, base_ver, latest_insp, latest_ver)

    db.add(
        HistoricalComparison(
            member_code=latest_insp.member_code,
            base_inspection_id=base_insp.id,
            target_inspection_id=latest_insp.id,
            alignment_method=comparison["alignment"]["method"],
            alignment_score=comparison["alignment"]["score"],
            comparable=comparison["comparable"],
            width_delta_mm=comparison.get("deltas", {}).get("max_width_delta_mm"),
            length_delta_mm=comparison.get("deltas", {}).get("length_delta_mm"),
            area_delta_mm2=comparison.get("deltas", {}).get("area_delta_mm2"),
            coverage_delta_pct=comparison.get("deltas", {}).get("coverage_delta_pct"),
            trend_status=comparison["trend_status"],
            summary_json=comparison,
        )
    )
    db.commit()

    timeline = [
        {
            "inspection_id": i.id,
            "inspection_datetime": i.inspection_datetime.isoformat() if i.inspection_datetime else None,
            "member_code": i.member_code,
            "priority": v.inspection_priority,
            "is_calibrated": v.is_calibrated,
            "calibration_mode": v.calibration_mode,
            "max_width_mm": v.max_width_mm,
            "avg_width_mm": v.avg_width_mm,
            "total_length_mm": v.total_length_mm,
            "total_area_mm2": v.total_area_mm2,
            "crack_coverage_pct": v.crack_coverage_pct,
            "crack_count": v.crack_count,
            "source_url": f"/api/inspections/{i.id}/image/source?version_id={v.id}",
            "overlay_url": f"/api/inspections/{i.id}/image/overlay?version_id={v.id}",
        }
        for i, v in records
    ]

    return {
        "comparison": comparison,
        "timeline": timeline,
    }


@router.get("/inspections/{inspection_id}/report/pdf")
def download_pdf_report(inspection_id: str, db: Session = Depends(get_db), version_id: Optional[int] = None):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    ver = _analysis_version(db, inspection_id, version_id)
    if not ver:
        raise HTTPException(status_code=400, detail="Run AI analysis before generating a PDF report.")

    img = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == inspection_id)
        .filter(UploadedImage.created_at <= ver.created_at)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    cal = (
        db.query(CalibrationRecord)
        .filter(CalibrationRecord.inspection_id == inspection_id)
        .filter(CalibrationRecord.created_at <= ver.created_at)
        .order_by(CalibrationRecord.id.desc())
        .first()
    )
    cracks = (
        db.query(CrackMeasurement)
        .filter(CrackMeasurement.version_id == ver.id)
        .order_by(CrackMeasurement.component_index.asc())
        .all()
    )

    # Check if an earlier comparable inspection exists for the same member
    comp_summary = None
    prior = (
        db.query(Inspection)
        .filter(
            Inspection.member_code == insp.member_code,
            Inspection.id != insp.id,
            Inspection.status == "analysed",
        )
        .order_by(desc(Inspection.inspection_datetime))
        .first()
    )
    if prior:
        prior_ver = (
            db.query(AnalysisVersion)
            .filter(AnalysisVersion.inspection_id == prior.id, AnalysisVersion.is_current == True)
            .first()
        )
        if prior_ver:
            comp_summary = compare_inspection_versions(prior, prior_ver, insp, ver)

    cfg = _load_runtime_settings(db)
    report_id = f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    pdf_path = settings.storage_root / "reports" / f"{inspection_id}_v{ver.version_number}_{report_id}.pdf"
    generate_inspection_pdf(
        output_path=pdf_path,
        report_id=report_id,
        organization=cfg.get("report_organization", "CrackSHM Structural Inspection Lab"),
        inspection=insp,
        version=ver,
        image=img,
        calibration=cal,
        cracks=cracks,
        comparison_summary=comp_summary,
    )

    db.add(
        GeneratedReport(
            id=report_id,
            inspection_id=inspection_id,
            version_id=ver.id,
            report_type="pdf",
            file_path=str(pdf_path),
        )
    )
    db.commit()

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"CrackSHM_Report_{inspection_id}_v{ver.version_number}.pdf",
    )


@router.get("/inspections/{inspection_id}/export/csv")
def export_csv(inspection_id: str, db: Session = Depends(get_db), version_id: Optional[int] = None):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    ver = _analysis_version(db, inspection_id, version_id)
    if not ver:
        raise HTTPException(status_code=400, detail="No analysis results available.")
    cracks = (
        db.query(CrackMeasurement)
        .filter(CrackMeasurement.version_id == ver.id)
        .order_by(CrackMeasurement.component_index.asc())
        .all()
    )
    csv_text = build_measurements_csv(insp, ver, cracks)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="CrackSHM_{inspection_id}_v{ver.version_number}.csv"'},
    )


@router.get("/inspections/{inspection_id}/export/json")
def export_json(inspection_id: str, db: Session = Depends(get_db), version_id: Optional[int] = None):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    ver = _analysis_version(db, inspection_id, version_id)
    if not ver:
        raise HTTPException(status_code=400, detail="No analysis results available.")
    img = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == inspection_id)
        .filter(UploadedImage.created_at <= ver.created_at)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    cal = (
        db.query(CalibrationRecord)
        .filter(CalibrationRecord.inspection_id == inspection_id)
        .filter(CalibrationRecord.created_at <= ver.created_at)
        .order_by(CalibrationRecord.id.desc())
        .first()
    )
    cracks = (
        db.query(CrackMeasurement)
        .filter(CrackMeasurement.version_id == ver.id)
        .order_by(CrackMeasurement.component_index.asc())
        .all()
    )
    json_text = build_inspection_json(insp, ver, cal, img, cracks)
    return Response(
        content=json_text,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="CrackSHM_{inspection_id}_v{ver.version_number}.json"'},
    )


@router.get("/inspections/{inspection_id}/export/dxf")
def export_dxf(inspection_id: str, db: Session = Depends(get_db), version_id: Optional[int] = None):
    ver = _analysis_version(db, inspection_id, version_id)
    if not ver:
        raise HTTPException(status_code=400, detail="No analysis results available.")
    mask_rec = db.query(SegmentationMask).filter(SegmentationMask.version_id == ver.id).first()
    if not mask_rec or not mask_rec.skeleton_mask_path:
        raise HTTPException(status_code=404, detail="Skeleton mask not found.")

    dxf_path = settings.storage_root / "reports" / f"{inspection_id}_v{ver.version_number}.dxf"
    export_skeleton_dxf(mask_rec.skeleton_mask_path, dxf_path, scale_mm_per_px=ver.scale_mm_per_px)
    return FileResponse(
        path=str(dxf_path),
        media_type="application/dxf",
        filename=f"CrackSHM_Skeleton_{inspection_id}_v{ver.version_number}.dxf",
    )


@router.get("/inspections/{inspection_id}/image/{kind}")
def get_inspection_image(
    inspection_id: str,
    kind: str,
    version_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    img_rec = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == inspection_id)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    cal = (
        db.query(CalibrationRecord)
        .filter(CalibrationRecord.inspection_id == inspection_id)
        .order_by(CalibrationRecord.id.desc())
        .first()
    )

    if kind == "original":
        path_str = img_rec.processed_path or img_rec.stored_path if img_rec else None
    elif kind == "thumbnail":
        path_str = img_rec.thumbnail_path or img_rec.stored_path if img_rec else None
    elif kind == "rectified":
        path_str = cal.rectified_image_path if cal else None
    else:
        if version_id is not None:
            ver = (
                db.query(AnalysisVersion)
                .filter(AnalysisVersion.inspection_id == inspection_id, AnalysisVersion.id == version_id)
                .first()
            )
        else:
            ver = (
                db.query(AnalysisVersion)
                .filter(AnalysisVersion.inspection_id == inspection_id, AnalysisVersion.is_current == True)
                .first()
            )
        if not ver:
            raise HTTPException(status_code=404, detail="Analysis version not found.")
        mask_rec = db.query(SegmentationMask).filter(SegmentationMask.version_id == ver.id).first()
        mapping = {
            "source": ver.source_image_path,
            "hairline": str(Path(mask_rec.raw_ai_mask_path).with_suffix(".review.png"))
            if mask_rec and "review_pixels" in (ver.preprocessing_params_json or {}) else None,
            "overlay": ver.overlay_path,
            "width_heatmap": ver.width_heatmap_path,
            "skeleton_vis": ver.skeleton_vis_path,
            "branch_vis": ver.branch_vis_path,
            "bbox_vis": ver.bbox_vis_path,
            "mask": (mask_rec.corrected_mask_path or mask_rec.refined_mask_path) if mask_rec else None,
            "raw_mask": mask_rec.raw_ai_mask_path if mask_rec else None,
            "skeleton_mask": mask_rec.skeleton_mask_path if mask_rec else None,
        }
        path_str = mapping.get(kind)

    if not path_str:
        raise HTTPException(status_code=404, detail=f"Image '{kind}' unavailable.")
    resolved = safe_resolve_path(settings.storage_root, path_str)
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail=f"File missing on disk for '{kind}'.")
    return FileResponse(path=str(resolved))


@router.get("/references")
def get_references():
    return {"repositories": REPOSITORY_REFERENCES, "module_mapping": MODULE_MAPPING}


@router.get("/dashboard/statistics")
def get_dashboard_statistics(db: Session = Depends(get_db)):
    all_inspections = (
        db.query(Inspection)
        .order_by(desc(Inspection.inspection_datetime), desc(Inspection.created_at))
        .all()
    )
    total_inspections = len(all_inspections)
    low_count = sum(1 for i in all_inspections if i.priority == "Low")
    mod_count = sum(1 for i in all_inspections if i.priority == "Moderate")
    high_count = sum(1 for i in all_inspections if i.priority == "High")
    review_count = sum(1 for i in all_inspections if i.requires_review or i.priority == "Review required")
    pending_count = sum(1 for i in all_inspections if i.status in ("draft", "image_uploaded", "processing"))

    current_versions = (
        db.query(AnalysisVersion)
        .filter(AnalysisVersion.is_current == True)
        .order_by(AnalysisVersion.created_at.asc())
        .all()
    )
    total_crack_components = sum(v.crack_count for v in current_versions)

    cal_widths = [v.avg_width_mm for v in current_versions if v.is_calibrated and v.avg_width_mm is not None]
    avg_cal_width_mm = round(sum(cal_widths) / len(cal_widths), 3) if cal_widths else None

    most_recent = _serialize_inspection(all_inspections[0], db) if all_inspections else None
    recent_history = [_serialize_inspection(i, db) for i in all_inspections[:8]]

    # Trend series grouped by date
    by_date: Dict[str, int] = {}
    for i in reversed(all_inspections):
        d_key = (i.inspection_datetime or i.created_at).strftime("%Y-%m-%d")
        by_date[d_key] = by_date.get(d_key, 0) + 1
    inspections_over_time = [{"date": k, "count": v} for k, v in by_date.items()]

    insp_map = {i.id: i for i in all_inspections}
    width_trends = []
    length_trends = []
    for v in current_versions:
        if v.is_calibrated:
            insp_obj = insp_map.get(v.inspection_id)
            label = f"{insp_obj.member_code if insp_obj else v.inspection_id} ({v.created_at.strftime('%m-%d')})"
            if v.max_width_mm is not None:
                width_trends.append(
                    {
                        "label": label,
                        "max_width_mm": v.max_width_mm,
                        "avg_width_mm": v.avg_width_mm,
                    }
                )
            if v.total_length_mm is not None:
                length_trends.append(
                    {
                        "label": label,
                        "total_length_mm": v.total_length_mm,
                    }
                )

    priority_distribution = [
        {"name": "Low", "value": low_count, "color": "#36754B"},
        {"name": "Moderate", "value": mod_count, "color": "#B7812D"},
        {"name": "High", "value": high_count, "color": "#B83A3A"},
        {
            "name": "Review / Unclassified",
            "value": sum(1 for i in all_inspections if i.priority in ("Review required", "Unclassified")),
            "color": "#64748B",
        },
    ]

    return {
        "total_inspections": total_inspections,
        "total_crack_components": total_crack_components,
        "low_priority_count": low_count,
        "moderate_priority_count": mod_count,
        "high_priority_count": high_count,
        "requires_review_count": review_count,
        "pending_count": pending_count,
        "avg_calibrated_width_mm": avg_cal_width_mm,
        "calibrated_record_count": len(cal_widths),
        "most_recent_inspection": most_recent,
        "recent_inspections": recent_history,
        "charts": {
            "inspections_over_time": inspections_over_time,
            "priority_distribution": priority_distribution,
            "width_trends": width_trends[-15:],
            "length_trends": length_trends[-15:],
        },
    }


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    cfg = _load_runtime_settings(db)
    rule_row = (
        db.query(InspectionClassificationRule)
        .filter(InspectionClassificationRule.is_active == True)
        .first()
    )
    return {
        "settings": cfg,
        "priority_rules": rule_row.rules_json if rule_row else DEFAULT_PRIORITY_RULES,
    }


@router.put("/settings")
def update_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)):
    valid_keys = set(DEFAULT_SETTINGS.keys())
    for k, v in payload.settings.items():
        if k not in valid_keys:
            continue
        row = db.query(ApplicationSetting).filter(ApplicationSetting.key == k).first()
        if row:
            row.value_json = v
        else:
            db.add(ApplicationSetting(key=k, value_json=v))

    if payload.priority_rules is not None:
        rule_row = (
            db.query(InspectionClassificationRule)
            .filter(InspectionClassificationRule.is_active == True)
            .first()
        )
        if rule_row:
            merged = {**DEFAULT_PRIORITY_RULES, **payload.priority_rules}
            rule_row.rules_json = merged
        else:
            db.add(
                InspectionClassificationRule(
                    name="default_educational_screening",
                    description=DEFAULT_PRIORITY_RULES["disclaimer"],
                    is_active=True,
                    rules_json={**DEFAULT_PRIORITY_RULES, **payload.priority_rules},
                )
            )
    db.commit()
    return get_settings(db)
