"""Deterministic mathematical unit tests using clearly labeled SYNTHETIC test masks."""

import math
from pathlib import Path
import sys
import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.calibration.calibrator import (
    calibrate_automatic_qr,
    calibrate_manual_four_point,
    calibrate_manual_two_point,
    generate_printable_qr_marker,
)
from app.services.classification.classifier import classify_inspection_priority
from app.services.image_processing.quality import assess_image_quality
from app.services.measurement.crack_metrics import measure_cracks, refine_crack_mask
from app.services.skeletonization.graph_analyzer import analyze_skeleton_topology, extract_skeleton


def test_synthetic_horizontal_crack_width_length_area():
    """SYNTHETIC DATA: Horizontal bar 200 px long x 10 px wide on 300x300 canvas."""
    mask = np.zeros((300, 300), dtype=np.uint8)
    mask[145:155, 50:250] = 255  # 10 px tall, 200 px wide -> area = 2000 px
    roi = np.ones((300, 300), dtype=np.uint8) * 255

    scale = 0.2  # 0.2 mm/px -> expected width ~2.0 mm, length ~40 mm, area = 80 mm^2
    res = measure_cracks(mask, roi, scale_mm_per_px=scale)

    assert res["crack_count"] == 1
    assert res["total_area_px"] == 2000
    assert abs(res["total_area_mm2"] - 80.0) < 0.1
    # Width via 2 * distanceTransform on 10 px bar -> ~10-11 px (~2.0-2.2 mm)
    assert 9.0 <= res["avg_width_px"] <= 11.5
    assert 1.8 <= res["avg_width_mm"] <= 2.3
    # Skeleton length of a 200x10 bar (Zhang-Suen trims ~4-5 px at each end)
    assert 180.0 <= res["total_length_px"] <= 202.0
    assert res["components"][0]["orientation_class"] == "Horizontal"


def test_synthetic_diagonal_crack_and_branching():
    """SYNTHETIC DATA: Diagonal line + Y-branch junction."""
    mask = np.zeros((300, 300), dtype=np.uint8)
    cv2.line(mask, (40, 40), (200, 200), 255, thickness=5)
    cv2.line(mask, (120, 120), (220, 60), 255, thickness=5)
    roi = np.ones((300, 300), dtype=np.uint8) * 255

    skel = extract_skeleton(mask)
    topo = analyze_skeleton_topology(skel)
    assert len(topo["endpoints"]) == 3
    assert len(topo["junctions"]) >= 1
    assert topo["branch_count"] >= 3

    res = measure_cracks(mask, roi, scale_mm_per_px=0.1)
    assert res["crack_count"] == 1
    assert res["components"][0]["junction_count"] >= 1
    assert res["components"][0]["branch_count"] >= 3


def test_synthetic_empty_mask_no_crack():
    """SYNTHETIC DATA: Blank mask with zero crack pixels."""
    mask = np.zeros((200, 200), dtype=np.uint8)
    roi = np.ones((200, 200), dtype=np.uint8) * 255
    res = measure_cracks(mask, roi, scale_mm_per_px=0.2)
    assert res["crack_count"] == 0
    assert res["total_area_px"] == 0
    assert res["crack_coverage_pct"] == 0.0


def test_synthetic_multiple_cracks_and_roi():
    """SYNTHETIC DATA: Two separate cracks, one outside ROI."""
    mask = np.zeros((300, 300), dtype=np.uint8)
    mask[40:46, 30:130] = 255  # Crack 1 inside ROI
    mask[220:226, 30:130] = 255  # Crack 2 outside ROI
    roi_poly = [[10, 10], [290, 10], [290, 150], [10, 150]]
    refined, roi_mask, params = refine_crack_mask(mask, min_component_area_px=10, roi_polygon=roi_poly)
    assert params["roi_applied"] is True
    res = measure_cracks(refined, roi_mask, scale_mm_per_px=None)
    assert res["crack_count"] == 1
    assert res["max_width_mm"] is None  # Uncalibrated must never fabricate mm


def test_calibration_two_point_and_four_point(tmp_path: Path):
    """SYNTHETIC DATA: Deterministic 2-point scale & 4-point perspective warp."""
    img = np.full((400, 400, 3), 210, dtype=np.uint8)
    two_pt = calibrate_manual_two_point(img, (50.0, 100.0), (300.0, 100.0), reference_size_mm=50.0)
    assert two_pt["status"] == "calibrated"
    assert math.isclose(two_pt["scale_mm_per_px"], 50.0 / 250.0, rel_tol=1e-4)

    rect_out = tmp_path / "rectified.png"
    four_pt = calibrate_manual_four_point(
        img,
        [[80.0, 80.0], [280.0, 90.0], [270.0, 290.0], [70.0, 280.0]],
        width_mm=50.0,
        height_mm=50.0,
        output_rectified_path=rect_out,
    )
    assert four_pt["status"] == "calibrated"
    assert four_pt["perspective_applied"] is True
    assert rect_out.is_file()


def test_qr_generation_and_automatic_detection(tmp_path: Path):
    """SYNTHETIC DATA: Printable 50 mm QR sheet embedded into synthetic concrete canvas."""
    qr_sheet = tmp_path / "marker.png"
    generate_printable_qr_marker(qr_sheet, size_mm=50.0)
    assert qr_sheet.is_file()

    marker_img = cv2.imread(str(qr_sheet), cv2.IMREAD_COLOR)
    # Resize marker sheet onto a clean synthetic concrete background
    canvas = np.full((1200, 1200, 3), 185, dtype=np.uint8)
    mh, mw = marker_img.shape[:2]
    scale = 450.0 / max(mh, mw)
    small_qr = cv2.resize(marker_img, (int(mw * scale), int(mh * scale)))
    canvas[100 : 100 + small_qr.shape[0], 100 : 100 + small_qr.shape[1]] = small_qr

    q = assess_image_quality(canvas)
    assert q["marker_visible"] is True

    rect_out = tmp_path / "qr_rect.png"
    cal = calibrate_automatic_qr(canvas, reference_size_mm=50.0, output_rectified_path=rect_out)
    assert cal["status"] == "calibrated"
    assert cal["perspective_applied"] is True
    assert cal["scale_mm_per_px"] > 0


def test_classification_gating_uncalibrated():
    metrics = {"crack_count": 1, "max_width_mm": None, "total_length_mm": None}
    comps = [{"max_width_mm": None, "length_mm": None, "branch_count": 1, "avg_width_px": 5.0}]
    out = classify_inspection_priority(metrics, comps, is_calibrated=False, quality_status="acceptable")
    assert out["priority"] == "Review required"
    assert out["requires_review"] is True


def test_pdf_report_escapes_xml_special_chars(tmp_path: Path):
    """Ensure notes containing <, >, & do not crash ReportLab Paragraph XML parsing."""
    from types import SimpleNamespace
    from datetime import datetime, timezone
    from app.services.reporting.pdf_report import generate_inspection_pdf

    insp = SimpleNamespace(
        id="INS-XML-01",
        project_name="Bridge & Culvert <Survey>",
        building_name="Block A & B",
        inspection_location="North Wall <Grid 1>",
        member_code="W-01",
        member_type="Concrete Wall",
        material_type="Concrete",
        surface_condition="Dry",
        inspector_name="A. Inspector & Co",
        inspection_datetime=datetime.now(timezone.utc),
        notes="Crack width < 0.3 mm & hairline > 10 mm",
        environmental_notes="Temp < 25C & humidity > 60%",
    )
    ver = SimpleNamespace(
        version_number=1,
        is_manually_corrected=False,
        inspection_priority="Low",
        calibration_mode="uncalibrated",
        is_calibrated=False,
        scale_mm_per_px=None,
        crack_count=0,
        geometric_pattern="None",
        max_width_mm=None,
        avg_width_mm=None,
        total_length_mm=None,
        total_area_mm2=None,
        crack_coverage_pct=0.0,
        dominant_angle_deg=None,
        source_image_path=None,
        overlay_path=None,
        skeleton_vis_path=None,
        model_name="segformer_b0",
        model_version="v1",
        analysis_mode="standard",
        device_used="cpu",
        inference_duration_ms=10.0,
        warnings_json=["Check < 2 px & contrast"],
    )
    out_pdf = tmp_path / "xml_safe.pdf"
    generate_inspection_pdf(out_pdf, "RPT-1", "Org <Lab> & Test", insp, ver, None, None, [])
    assert out_pdf.is_file() and out_pdf.read_bytes()[:4] == b"%PDF"
