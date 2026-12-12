"""End-to-end inspection analysis & recalculation pipeline."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid
import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import (
    AnalysisJob,
    AnalysisVersion,
    ApplicationSetting,
    CalibrationRecord,
    CrackMeasurement,
    Inspection,
    InspectionClassificationRule,
    SegmentationMask,
    UploadedImage,
)
from app.database.session import DEFAULT_PRIORITY_RULES, DEFAULT_SETTINGS, SessionLocal
from app.services.classification.classifier import classify_inspection_priority
from app.services.image_processing.quality import load_and_orient_image
from app.services.measurement.crack_metrics import (
    measure_cracks,
    refine_crack_mask,
    render_visualizations,
)
from app.services.segmentation.manager import segmentation_manager


def _load_runtime_settings(db: Session) -> Dict[str, Any]:
    cfg = dict(DEFAULT_SETTINGS)
    for row in db.query(ApplicationSetting).all():
        cfg[row.key] = row.value_json
    return cfg


def _load_active_rules(db: Session) -> Dict[str, Any]:
    row = (
        db.query(InspectionClassificationRule)
        .filter(InspectionClassificationRule.is_active == True)
        .first()
    )
    if row and row.rules_json:
        return dict(row.rules_json)
    return dict(DEFAULT_PRIORITY_RULES)


def _update_job(
    db: Session,
    job_id: str,
    status: str,
    stage: str,
    progress: int,
    device_used: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        return
    job.status = status
    job.stage = stage
    job.progress_pct = progress
    if device_used is not None:
        job.device_used = device_used
    if error_message is not None:
        job.error_message = error_message
    if status == "running" and job.started_at is None:
        job.started_at = datetime.now(timezone.utc)
    if status in ("completed", "failed"):
        job.completed_at = datetime.now(timezone.utc)
    db.commit()


def execute_analysis_job(
    job_id: str,
    inspection_id: str,
    model_name: str,
    analysis_mode: str,
    device_mode: str,
    conf_threshold: float,
    seg_threshold: float,
    patch_size: int,
    patch_overlap: float,
    roi_polygon: Optional[List[List[float]]] = None,
) -> None:
    """Background worker executing real AI segmentation, measurement, classification, and visualization."""
    db = SessionLocal()
    try:
        inspection = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if not inspection:
            _update_job(db, job_id, "failed", "Inspection missing", 0, error_message="Inspection not found.")
            return

        image_rec = (
            db.query(UploadedImage)
            .filter(UploadedImage.inspection_id == inspection_id)
            .order_by(UploadedImage.id.desc())
            .first()
        )
        if not image_rec:
            _update_job(db, job_id, "failed", "No image uploaded", 0, error_message="Upload an image before running analysis.")
            return

        calibration = (
            db.query(CalibrationRecord)
            .filter(CalibrationRecord.inspection_id == inspection_id)
            .order_by(CalibrationRecord.id.desc())
            .first()
        )

        _update_job(db, job_id, "running", "Loading & orienting source image", 15)
        valid_warp_mask: Optional[np.ndarray] = None
        if calibration and calibration.perspective_applied and calibration.rectified_image_path and Path(calibration.rectified_image_path).is_file():
            source_path = calibration.rectified_image_path
            source_bgr = cv2.imread(source_path, cv2.IMREAD_COLOR)
            valid_mask_candidate = Path(source_path).with_name(f"{Path(source_path).stem}_valid.png")
            if valid_mask_candidate.is_file():
                valid_warp_mask = cv2.imread(str(valid_mask_candidate), cv2.IMREAD_GRAYSCALE)
        else:
            source_path = image_rec.processed_path or image_rec.stored_path
            source_bgr, _, _, _ = load_and_orient_image(source_path)

        if source_bgr is None:
            raise RuntimeError("Failed to read inspection image from storage.")

        _update_job(db, job_id, "running", f"Running {model_name} ({analysis_mode}) segmentation", 40)
        seg_res = segmentation_manager.predict(
            model_id=model_name,
            image_bgr=source_bgr,
            analysis_mode=analysis_mode,
            device_mode=device_mode,
            conf_threshold=conf_threshold,
            seg_threshold=seg_threshold,
            patch_size=patch_size,
            patch_overlap=patch_overlap,
        )

        _update_job(db, job_id, "running", "Refining mask, skeletonizing & measuring cracks", 70, device_used=seg_res.device_used)
        raw_bin = seg_res.binary_mask
        if valid_warp_mask is not None and valid_warp_mask.shape[:2] == raw_bin.shape[:2]:
            raw_bin = cv2.bitwise_and(raw_bin, valid_warp_mask)
        refined_mask, valid_roi_mask, preproc_params = refine_crack_mask(
            raw_bin, min_component_area_px=16, roi_polygon=roi_polygon
        )
        if valid_warp_mask is not None and valid_warp_mask.shape[:2] == valid_roi_mask.shape[:2]:
            valid_roi_mask = cv2.bitwise_and(valid_roi_mask, valid_warp_mask)

        app_cfg = _load_runtime_settings(db)
        precision = int(app_cfg.get("measurement_precision", 2))
        is_calibrated = bool(calibration and calibration.status == "calibrated" and calibration.scale_mm_per_px)
        scale = float(calibration.scale_mm_per_px) if is_calibrated else None
        cal_mode = calibration.mode if calibration else "uncalibrated"

        metrics = measure_cracks(
            mask=refined_mask,
            valid_roi_mask=valid_roi_mask,
            scale_mm_per_px=scale,
            instance_confidences=seg_res.confidences if seg_res.confidences else None,
            precision=precision,
        )

        rules = _load_active_rules(db)
        cls_out = classify_inspection_priority(
            metrics=metrics,
            components=metrics["components"],
            is_calibrated=is_calibrated,
            quality_status=image_rec.quality_status,
            member_type=inspection.member_type,
            rules=rules,
        )

        _update_job(db, job_id, "running", "Rendering engineering visualizations", 88, device_used=seg_res.device_used)

        # Versioning
        prev_versions = (
            db.query(AnalysisVersion)
            .filter(AnalysisVersion.inspection_id == inspection_id)
            .all()
        )
        next_ver_num = max([v.version_number for v in prev_versions], default=0) + 1
        for pv in prev_versions:
            pv.is_current = False

        prefix = f"{inspection_id}_v{next_ver_num}_{uuid.uuid4().hex[:6]}"
        raw_mask_path = settings.storage_root / "masks" / f"{prefix}_raw_ai.png"
        refined_mask_path = settings.storage_root / "masks" / f"{prefix}_refined.png"
        skel_mask_path = settings.storage_root / "skeletons" / f"{prefix}_skeleton.png"

        if seg_res.review_mask is not None:
            candidates = (seg_res.review_mask > 0) & (valid_roi_mask > 0) & (refined_mask == 0)
            review_image = source_bgr.copy()
            review_image[refined_mask > 0] = (30, 30, 220)
            review_image[candidates] = (0, 185, 255)
            if not cv2.imwrite(str(raw_mask_path.with_suffix(".review.png")), review_image):
                raise RuntimeError("Failed to save hairline review image.")
            seg_res.metadata["review_pixels"] = int(candidates.sum())

        cv2.imwrite(str(raw_mask_path), seg_res.binary_mask)
        cv2.imwrite(str(refined_mask_path), refined_mask)
        cv2.imwrite(str(skel_mask_path), metrics["skeleton_mask"])

        vis_paths = render_visualizations(
            source_bgr=source_bgr,
            mask=refined_mask,
            skeleton_mask=metrics["skeleton_mask"],
            dist_transform=metrics["dist_transform"],
            components=metrics["components"],
            endpoints=metrics["all_endpoints"],
            junctions=metrics["all_junctions"],
            output_dir=settings.storage_root / "processed",
            prefix=prefix,
        )

        all_warnings = list(
            dict.fromkeys(
                (seg_res.warnings or [])
                + (metrics.get("warnings") or [])
                + (image_rec.quality_warnings_json or [])
            )
        )

        version = AnalysisVersion(
            inspection_id=inspection_id,
            version_number=next_ver_num,
            source_type="ai_initial" if next_ver_num == 1 else "reanalysis",
            model_name=seg_res.model_name,
            model_version=seg_res.model_version,
            device_used=seg_res.device_used,
            analysis_mode=seg_res.analysis_mode,
            inference_duration_ms=seg_res.inference_duration_ms,
            confidence_available=seg_res.confidence_available,
            mean_confidence=seg_res.mean_confidence,
            crack_count=metrics["crack_count"],
            network_count=metrics["network_count"],
            min_width_px=metrics["min_width_px"],
            max_width_px=metrics["max_width_px"],
            avg_width_px=metrics["avg_width_px"],
            median_width_px=metrics["median_width_px"],
            total_length_px=metrics["total_length_px"],
            total_area_px=metrics["total_area_px"],
            min_width_mm=metrics["min_width_mm"],
            max_width_mm=metrics["max_width_mm"],
            avg_width_mm=metrics["avg_width_mm"],
            median_width_mm=metrics["median_width_mm"],
            total_length_mm=metrics["total_length_mm"],
            total_area_mm2=metrics["total_area_mm2"],
            crack_coverage_pct=metrics["crack_coverage_pct"],
            dominant_angle_deg=metrics["dominant_angle_deg"],
            geometric_pattern=metrics["geometric_pattern"],
            inspection_priority=cls_out["priority"],
            scale_mm_per_px=scale,
            calibration_mode=cal_mode,
            is_calibrated=is_calibrated,
            rule_snapshot_json=cls_out["rules_used"],
            preprocessing_params_json={
                **preproc_params,
                **(seg_res.metadata or {}),
                "classification_reasons": cls_out["reasons"],
            },
            warnings_json=all_warnings,
            is_manually_corrected=False,
            source_image_path=str(source_path),
            overlay_path=vis_paths["overlay_path"],
            width_heatmap_path=vis_paths["width_heatmap_path"],
            skeleton_vis_path=vis_paths["skeleton_vis_path"],
            branch_vis_path=vis_paths["branch_vis_path"],
            bbox_vis_path=vis_paths["bbox_vis_path"],
            is_current=True,
        )
        db.add(version)
        db.flush()

        h_img, w_img = refined_mask.shape[:2]
        db.add(
            SegmentationMask(
                version_id=version.id,
                raw_ai_mask_path=str(raw_mask_path),
                refined_mask_path=str(refined_mask_path),
                corrected_mask_path=None,
                skeleton_mask_path=str(skel_mask_path),
                roi_polygon_json=roi_polygon,
                width_px=w_img,
                height_px=h_img,
            )
        )

        for comp in metrics["components"]:
            db.add(
                CrackMeasurement(
                    version_id=version.id,
                    crack_label=comp["crack_label"],
                    component_index=comp["component_index"],
                    min_width_px=comp["min_width_px"],
                    max_width_px=comp["max_width_px"],
                    avg_width_px=comp["avg_width_px"],
                    median_width_px=comp["median_width_px"],
                    min_width_mm=comp["min_width_mm"],
                    max_width_mm=comp["max_width_mm"],
                    avg_width_mm=comp["avg_width_mm"],
                    median_width_mm=comp["median_width_mm"],
                    length_px=comp["length_px"],
                    length_mm=comp["length_mm"],
                    area_px=comp["area_px"],
                    area_mm2=comp["area_mm2"],
                    orientation_deg=comp["orientation_deg"],
                    orientation_class=comp["orientation_class"],
                    geometric_pattern=comp["geometric_pattern"],
                    endpoint_count=comp["endpoint_count"],
                    junction_count=comp["junction_count"],
                    branch_count=comp["branch_count"],
                    confidence=comp["confidence"],
                    bbox_json=comp["bbox"],
                    centroid_json=comp["centroid"],
                    priority=comp["priority"],
                    warnings_json=comp["warnings"],
                    width_profile_json=comp["width_profile"],
                )
            )

        inspection.status = "analysed"
        inspection.priority = cls_out["priority"]
        inspection.requires_review = cls_out["requires_review"]
        inspection.calibration_status = "calibrated" if is_calibrated else "uncalibrated"
        inspection.quality_warnings_json = image_rec.quality_warnings_json or []

        db.commit()
        _update_job(db, job_id, "completed", "Analysis complete", 100, device_used=seg_res.device_used)
    except Exception as exc:
        db.rollback()
        _update_job(db, job_id, "failed", "Analysis failed", 0, error_message=str(exc))
        insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if insp and insp.status == "draft":
            insp.status = "failed"
            db.commit()
    finally:
        db.close()


def recalculate_from_corrected_mask(
    db: Session,
    inspection_id: str,
    corrected_mask: np.ndarray,
    roi_polygon: Optional[List[List[float]]] = None,
) -> AnalysisVersion:
    """Create a new AnalysisVersion from a manually corrected mask while preserving original AI versions."""
    inspection = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not inspection:
        raise ValueError("Inspection not found.")

    current_ver = (
        db.query(AnalysisVersion)
        .filter(AnalysisVersion.inspection_id == inspection_id, AnalysisVersion.is_current == True)
        .first()
    )
    if not current_ver:
        raise ValueError("No existing analysis version found for recalculation.")

    image_rec = (
        db.query(UploadedImage)
        .filter(UploadedImage.inspection_id == inspection_id)
        .order_by(UploadedImage.id.desc())
        .first()
    )
    calibration = (
        db.query(CalibrationRecord)
        .filter(CalibrationRecord.inspection_id == inspection_id)
        .order_by(CalibrationRecord.id.desc())
        .first()
    )

    prev_mask_rec = (
        db.query(SegmentationMask)
        .filter(SegmentationMask.version_id == current_ver.id)
        .first()
    )

    source_path = current_ver.source_image_path or (image_rec.processed_path if image_rec else None)
    source_bgr = cv2.imread(source_path, cv2.IMREAD_COLOR)
    if source_bgr is None:
        raise RuntimeError("Source image could not be loaded for recalculation.")

    # Ensure mask dimensions match source image
    sh, sw = source_bgr.shape[:2]
    if corrected_mask.shape[:2] != (sh, sw):
        corrected_mask = cv2.resize(corrected_mask, (sw, sh), interpolation=cv2.INTER_NEAREST)

    refined_mask, valid_roi_mask, preproc_params = refine_crack_mask(
        corrected_mask, min_component_area_px=8, roi_polygon=roi_polygon
    )

    app_cfg = _load_runtime_settings(db)
    precision = int(app_cfg.get("measurement_precision", 2))
    is_calibrated = bool(calibration and calibration.status == "calibrated" and calibration.scale_mm_per_px)
    scale = float(calibration.scale_mm_per_px) if is_calibrated else None

    metrics = measure_cracks(
        mask=refined_mask,
        valid_roi_mask=valid_roi_mask,
        scale_mm_per_px=scale,
        instance_confidences=None,
        precision=precision,
    )

    rules = _load_active_rules(db)
    cls_out = classify_inspection_priority(
        metrics=metrics,
        components=metrics["components"],
        is_calibrated=is_calibrated,
        quality_status=image_rec.quality_status if image_rec else "acceptable",
        member_type=inspection.member_type,
        rules=rules,
    )

    prev_versions = (
        db.query(AnalysisVersion)
        .filter(AnalysisVersion.inspection_id == inspection_id)
        .all()
    )
    next_ver_num = max([v.version_number for v in prev_versions], default=0) + 1
    for pv in prev_versions:
        pv.is_current = False

    prefix = f"{inspection_id}_v{next_ver_num}_{uuid.uuid4().hex[:6]}"
    corrected_mask_path = settings.storage_root / "masks" / f"{prefix}_corrected.png"
    skel_mask_path = settings.storage_root / "skeletons" / f"{prefix}_skeleton.png"
    cv2.imwrite(str(corrected_mask_path), refined_mask)
    cv2.imwrite(str(skel_mask_path), metrics["skeleton_mask"])

    vis_paths = render_visualizations(
        source_bgr=source_bgr,
        mask=refined_mask,
        skeleton_mask=metrics["skeleton_mask"],
        dist_transform=metrics["dist_transform"],
        components=metrics["components"],
        endpoints=metrics["all_endpoints"],
        junctions=metrics["all_junctions"],
        output_dir=settings.storage_root / "processed",
        prefix=prefix,
    )

    now = datetime.now(timezone.utc)
    new_ver = AnalysisVersion(
        inspection_id=inspection_id,
        version_number=next_ver_num,
        source_type="manual_corrected",
        model_name=current_ver.model_name,
        model_version=current_ver.model_version,
        device_used=current_ver.device_used,
        analysis_mode=current_ver.analysis_mode,
        inference_duration_ms=current_ver.inference_duration_ms,
        confidence_available=False,
        mean_confidence=None,
        crack_count=metrics["crack_count"],
        network_count=metrics["network_count"],
        min_width_px=metrics["min_width_px"],
        max_width_px=metrics["max_width_px"],
        avg_width_px=metrics["avg_width_px"],
        median_width_px=metrics["median_width_px"],
        total_length_px=metrics["total_length_px"],
        total_area_px=metrics["total_area_px"],
        min_width_mm=metrics["min_width_mm"],
        max_width_mm=metrics["max_width_mm"],
        avg_width_mm=metrics["avg_width_mm"],
        median_width_mm=metrics["median_width_mm"],
        total_length_mm=metrics["total_length_mm"],
        total_area_mm2=metrics["total_area_mm2"],
        crack_coverage_pct=metrics["crack_coverage_pct"],
        dominant_angle_deg=metrics["dominant_angle_deg"],
        geometric_pattern=metrics["geometric_pattern"],
        inspection_priority=cls_out["priority"],
        scale_mm_per_px=scale,
        calibration_mode=calibration.mode if is_calibrated else "uncalibrated",
        is_calibrated=is_calibrated,
        rule_snapshot_json=cls_out["rules_used"],
        preprocessing_params_json={
            **preproc_params,
            "classification_reasons": cls_out["reasons"],
            "derived_from_version": current_ver.version_number,
        },
        warnings_json=list(dict.fromkeys((metrics.get("warnings") or []) + ["Manually corrected segmentation mask."])),
        is_manually_corrected=True,
        corrected_at=now,
        source_image_path=source_path,
        overlay_path=vis_paths["overlay_path"],
        width_heatmap_path=vis_paths["width_heatmap_path"],
        skeleton_vis_path=vis_paths["skeleton_vis_path"],
        branch_vis_path=vis_paths["branch_vis_path"],
        bbox_vis_path=vis_paths["bbox_vis_path"],
        is_current=True,
    )
    db.add(new_ver)
    db.flush()

    db.add(
        SegmentationMask(
            version_id=new_ver.id,
            raw_ai_mask_path=prev_mask_rec.raw_ai_mask_path if prev_mask_rec else str(corrected_mask_path),
            refined_mask_path=str(corrected_mask_path),
            corrected_mask_path=str(corrected_mask_path),
            skeleton_mask_path=str(skel_mask_path),
            roi_polygon_json=roi_polygon,
            width_px=sw,
            height_px=sh,
        )
    )

    for comp in metrics["components"]:
        db.add(
            CrackMeasurement(
                version_id=new_ver.id,
                crack_label=comp["crack_label"],
                component_index=comp["component_index"],
                min_width_px=comp["min_width_px"],
                max_width_px=comp["max_width_px"],
                avg_width_px=comp["avg_width_px"],
                median_width_px=comp["median_width_px"],
                min_width_mm=comp["min_width_mm"],
                max_width_mm=comp["max_width_mm"],
                avg_width_mm=comp["avg_width_mm"],
                median_width_mm=comp["median_width_mm"],
                length_px=comp["length_px"],
                length_mm=comp["length_mm"],
                area_px=comp["area_px"],
                area_mm2=comp["area_mm2"],
                orientation_deg=comp["orientation_deg"],
                orientation_class=comp["orientation_class"],
                geometric_pattern=comp["geometric_pattern"],
                endpoint_count=comp["endpoint_count"],
                junction_count=comp["junction_count"],
                branch_count=comp["branch_count"],
                confidence=None,
                bbox_json=comp["bbox"],
                centroid_json=comp["centroid"],
                priority=comp["priority"],
                warnings_json=comp["warnings"],
                width_profile_json=comp["width_profile"],
            )
        )

    inspection.priority = cls_out["priority"]
    inspection.requires_review = cls_out["requires_review"]
    inspection.status = "analysed"
    db.commit()
    db.refresh(new_ver)
    return new_ver
