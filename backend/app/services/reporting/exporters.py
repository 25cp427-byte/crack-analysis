"""CSV, JSON, and DXF skeleton export utilities."""

import csv
import io
import json
from pathlib import Path
from typing import Any, Dict, List
import cv2
import ezdxf
import networkx as nx
from app.services.skeletonization.graph_analyzer import analyze_skeleton_topology


def build_measurements_csv(inspection: Any, version: Any, cracks: List[Any]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "inspection_id",
            "version_number",
            "member_code",
            "crack_label",
            "min_width_mm",
            "max_width_mm",
            "avg_width_mm",
            "median_width_mm",
            "length_mm",
            "area_mm2",
            "min_width_px",
            "max_width_px",
            "avg_width_px",
            "length_px",
            "area_px",
            "orientation_deg",
            "orientation_class",
            "geometric_pattern",
            "endpoint_count",
            "junction_count",
            "branch_count",
            "confidence",
            "priority",
            "scale_mm_per_px",
            "calibration_mode",
            "is_manually_corrected",
            "warnings",
        ]
    )
    for c in cracks:
        writer.writerow(
            [
                inspection.id,
                version.version_number,
                inspection.member_code,
                c.crack_label,
                c.min_width_mm if c.min_width_mm is not None else "N/A",
                c.max_width_mm if c.max_width_mm is not None else "N/A",
                c.avg_width_mm if c.avg_width_mm is not None else "N/A",
                c.median_width_mm if c.median_width_mm is not None else "N/A",
                c.length_mm if c.length_mm is not None else "N/A",
                c.area_mm2 if c.area_mm2 is not None else "N/A",
                c.min_width_px,
                c.max_width_px,
                c.avg_width_px,
                c.length_px,
                c.area_px,
                c.orientation_deg,
                c.orientation_class,
                c.geometric_pattern,
                c.endpoint_count,
                c.junction_count,
                c.branch_count,
                c.confidence if c.confidence is not None else "N/A",
                c.priority,
                version.scale_mm_per_px if version.scale_mm_per_px is not None else "Uncalibrated",
                version.calibration_mode,
                version.is_manually_corrected,
                "; ".join(c.warnings_json or []),
            ]
        )
    return output.getvalue()


def build_inspection_json(
    inspection: Any, version: Any, calibration: Any, image: Any, cracks: List[Any]
) -> str:
    payload: Dict[str, Any] = {
        "inspection": {
            "id": inspection.id,
            "project_name": inspection.project_name,
            "building_name": inspection.building_name,
            "inspection_location": inspection.inspection_location,
            "member_code": inspection.member_code,
            "member_type": inspection.member_type,
            "material_type": inspection.material_type,
            "surface_condition": inspection.surface_condition,
            "inspector_name": inspection.inspector_name,
            "inspection_datetime": inspection.inspection_datetime.isoformat()
            if inspection.inspection_datetime
            else None,
            "environmental_notes": inspection.environmental_notes,
            "notes": inspection.notes,
        },
        "image_quality": {
            "filename": image.original_filename if image else None,
            "resolution_px": [image.width_px, image.height_px] if image else None,
            "quality_status": image.quality_status if image else None,
            "quality_metrics": image.quality_metrics_json if image else {},
            "quality_warnings": image.quality_warnings_json if image else [],
        },
        "calibration": {
            "mode": version.calibration_mode,
            "is_calibrated": version.is_calibrated,
            "scale_mm_per_px": version.scale_mm_per_px,
            "reference_size_mm": calibration.reference_size_mm if calibration else None,
            "perspective_applied": calibration.perspective_applied if calibration else False,
            "limitations": calibration.limitations if calibration else "Uncalibrated",
        },
        "analysis_version": {
            "version_number": version.version_number,
            "source_type": version.source_type,
            "model_name": version.model_name,
            "model_version": version.model_version,
            "device_used": version.device_used,
            "analysis_mode": version.analysis_mode,
            "inference_duration_ms": version.inference_duration_ms,
            "is_manually_corrected": version.is_manually_corrected,
            "corrected_at": version.corrected_at.isoformat() if version.corrected_at else None,
            "crack_count": version.crack_count,
            "max_width_mm": version.max_width_mm,
            "avg_width_mm": version.avg_width_mm,
            "total_length_mm": version.total_length_mm,
            "total_area_mm2": version.total_area_mm2,
            "crack_coverage_pct": version.crack_coverage_pct,
            "dominant_angle_deg": version.dominant_angle_deg,
            "geometric_pattern": version.geometric_pattern,
            "inspection_priority": version.inspection_priority,
            "crack_depth": "Unavailable from single RGB image",
            "warnings": version.warnings_json or [],
            "rules_used": version.rule_snapshot_json or {},
        },
        "cracks": [
            {
                "crack_label": c.crack_label,
                "min_width_mm": c.min_width_mm,
                "max_width_mm": c.max_width_mm,
                "avg_width_mm": c.avg_width_mm,
                "median_width_mm": c.median_width_mm,
                "length_mm": c.length_mm,
                "area_mm2": c.area_mm2,
                "min_width_px": c.min_width_px,
                "max_width_px": c.max_width_px,
                "avg_width_px": c.avg_width_px,
                "length_px": c.length_px,
                "area_px": c.area_px,
                "orientation_deg": c.orientation_deg,
                "orientation_class": c.orientation_class,
                "geometric_pattern": c.geometric_pattern,
                "endpoint_count": c.endpoint_count,
                "junction_count": c.junction_count,
                "branch_count": c.branch_count,
                "confidence": c.confidence,
                "bbox": c.bbox_json,
                "priority": c.priority,
                "warnings": c.warnings_json or [],
            }
            for c in cracks
        ],
    }
    return json.dumps(payload, indent=2)


def export_skeleton_dxf(
    skeleton_mask_path: str | Path,
    output_dxf_path: Path,
    scale_mm_per_px: float | None = None,
) -> Path:
    """Export the crack skeleton NetworkX graph edges as CAD DXF polylines/lines."""
    skel_img = cv2.imread(str(skeleton_mask_path), cv2.IMREAD_GRAYSCALE)
    if skel_img is None:
        raise FileNotFoundError(f"Skeleton image not found: {skeleton_mask_path}")

    h, _ = skel_img.shape[:2]
    topo = analyze_skeleton_topology(skel_img)
    G: nx.Graph = topo["graph"]

    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    doc.layers.add("CRACK_SKELETON", color=1)
    doc.layers.add("CRACK_JUNCTIONS", color=3)
    doc.layers.add("CRACK_ENDPOINTS", color=5)

    scale = float(scale_mm_per_px) if scale_mm_per_px else 1.0

    for (y1, x1), (y2, x2) in G.edges():
        # Flip Y so CAD coordinates are upright
        msp.add_line(
            (x1 * scale, (h - y1) * scale),
            (x2 * scale, (h - y2) * scale),
            dxfattribs={"layer": "CRACK_SKELETON"},
        )
    for x, y in topo["junctions"]:
        msp.add_circle(
            (x * scale, (h - y) * scale),
            radius=2.0 * scale,
            dxfattribs={"layer": "CRACK_JUNCTIONS"},
        )
    for x, y in topo["endpoints"]:
        msp.add_circle(
            (x * scale, (h - y) * scale),
            radius=1.5 * scale,
            dxfattribs={"layer": "CRACK_ENDPOINTS"},
        )

    output_dxf_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_dxf_path))
    return output_dxf_path
