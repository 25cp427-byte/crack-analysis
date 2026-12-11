"""A4 Engineering PDF Inspection Report Generator using ReportLab."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from PIL import Image as PILImage


NAVY = colors.HexColor("#203647")
SLATE = colors.HexColor("#315D78")
BORDER = colors.HexColor("#DCE1E7")
BG_LIGHT = colors.HexColor("#F5F6F8")
TEXT_MAIN = colors.HexColor("#1F2937")
TEXT_MUTED = colors.HexColor("#64748B")

PRIORITY_COLORS = {
    "Low": colors.HexColor("#36754B"),
    "Moderate": colors.HexColor("#B7812D"),
    "High": colors.HexColor("#B83A3A"),
    "Review required": colors.HexColor("#B7812D"),
    "Unclassified": colors.HexColor("#64748B"),
}


def _fit_image(path: Optional[str], max_w_mm: float, max_h_mm: float) -> Optional[RLImage]:
    if not path or not Path(path).is_file():
        return None
    with PILImage.open(path) as im:
        iw, ih = im.size
    if iw <= 0 or ih <= 0:
        return None
    max_w = max_w_mm * mm
    max_h = max_h_mm * mm
    ratio = min(max_w / iw, max_h / ih)
    return RLImage(str(path), width=iw * ratio, height=ih * ratio)


def _fmt(val: Any, suffix: str = "") -> str:
    if val is None:
        return "Unavailable"
    return f"{val}{suffix}"


def _draw_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(
        18 * mm,
        11 * mm,
        "CrackSHM — Structural Inspection Assistance Report | Not a certified structural safety determination",
    )
    canvas.drawRightString(A4[0] - 18 * mm, 11 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_inspection_pdf(
    output_path: Path,
    report_id: str,
    organization: str,
    inspection: Any,
    version: Any,
    image: Any,
    calibration: Any,
    cracks: List[Any],
    comparison_summary: Optional[Dict[str, Any]] = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"CrackSHM Inspection Report - {inspection.id}",
    )

    styles = getSampleStyleSheet()
    h_title = ParagraphStyle(
        "TitleStyle", parent=styles["Heading1"], fontSize=17, textColor=NAVY, spaceAfter=4
    )
    h_sec = ParagraphStyle(
        "SecStyle", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=4
    )
    body = ParagraphStyle(
        "BodyStyle", parent=styles["Normal"], fontSize=9, leading=13, textColor=TEXT_MAIN
    )
    small = ParagraphStyle(
        "SmallStyle", parent=styles["Normal"], fontSize=8, leading=11, textColor=TEXT_MUTED
    )

    story = []

    # 1-6. Header, Report ID, Date, Inspector, Structure, Member Details
    story.append(Paragraph("STRUCTURAL CRACK INSPECTION REPORT", h_title))
    story.append(
        Paragraph(
            f"<b>Organization:</b> {xml_escape(str(organization))} &nbsp;|&nbsp; "
            f"<b>Report ID:</b> {xml_escape(str(report_id))} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            small,
        )
    )
    story.append(Spacer(1, 6))

    meta_rows = [
        ["Inspection ID", inspection.id, "Project Name", inspection.project_name],
        ["Structure / Building", inspection.building_name, "Location", inspection.inspection_location],
        ["Member ID", inspection.member_code, "Member Type", inspection.member_type],
        ["Material Type", inspection.material_type, "Surface Condition", inspection.surface_condition],
        [
            "Inspector",
            inspection.inspector_name,
            "Inspection Date",
            inspection.inspection_datetime.strftime("%Y-%m-%d %H:%M UTC")
            if inspection.inspection_datetime
            else "N/A",
        ],
        [
            "Analysis Version",
            f"v{version.version_number} ({'Manually Corrected' if version.is_manually_corrected else 'AI Analysis'})",
            "Inspection Priority",
            version.inspection_priority,
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[34 * mm, 52 * mm, 34 * mm, 54 * mm])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), BG_LIGHT),
                ("BACKGROUND", (2, 0), (2, -1), BG_LIGHT),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_MAIN),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_tbl)

    # 10-12. Calibration, Quality, and Summary
    story.append(Paragraph("1. Calibration & Image Quality Assessment", h_sec))
    q_metrics = (image.quality_metrics_json or {}) if image else {}
    cal_rows = [
        ["Calibration Mode", version.calibration_mode, "Calibration Status", "Calibrated" if version.is_calibrated else "Uncalibrated"],
        [
            "Scale (mm / pixel)",
            f"{version.scale_mm_per_px:.5f}" if version.scale_mm_per_px else "Unavailable",
            "Perspective Rectified",
            "Yes" if (calibration and calibration.perspective_applied) else "No",
        ],
        [
            "Image Resolution",
            f"{image.width_px} x {image.height_px} px" if image else "N/A",
            "Quality Status",
            (image.quality_status.upper() if image else "N/A"),
        ],
        [
            "Blur Score (Laplacian)",
            str(q_metrics.get("blur_laplacian", "N/A")),
            "Brightness / Contrast",
            f"{q_metrics.get('mean_brightness', 'N/A')} / {q_metrics.get('rms_contrast', 'N/A')}",
        ],
    ]
    cal_tbl = Table(cal_rows, colWidths=[38 * mm, 48 * mm, 38 * mm, 50 * mm])
    cal_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), BG_LIGHT),
                ("BACKGROUND", (2, 0), (2, -1), BG_LIGHT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(cal_tbl)

    story.append(Paragraph("2. Crack Measurement Summary & Geometric Classification", h_sec))
    sum_rows = [
        ["Crack Components", str(version.crack_count), "Geometric Pattern", version.geometric_pattern],
        ["Max Crack Width", _fmt(version.max_width_mm, " mm"), "Avg Crack Width", _fmt(version.avg_width_mm, " mm")],
        ["Total Crack Length", _fmt(version.total_length_mm, " mm"), "Total Crack Area", _fmt(version.total_area_mm2, " mm²")],
        ["Crack Coverage", f"{version.crack_coverage_pct:.3f} %", "Dominant Angle", _fmt(version.dominant_angle_deg, "°")],
        ["Crack Depth", "Unavailable (single RGB photo)", "Inspection Priority", version.inspection_priority],
    ]
    sum_tbl = Table(sum_rows, colWidths=[38 * mm, 48 * mm, 38 * mm, 50 * mm])
    sum_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), BG_LIGHT),
                ("BACKGROUND", (2, 0), (2, -1), BG_LIGHT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(sum_tbl)

    # 7-9. Visual Documentation (Original, Overlay, Skeleton)
    story.append(Paragraph("3. Photographic & Segmentation Documentation", h_sec))
    orig_img = _fit_image(version.source_image_path or (image.stored_path if image else None), 55, 55)
    ovl_img = _fit_image(version.overlay_path, 55, 55)
    skel_img = _fit_image(version.skeleton_vis_path, 55, 55)
    img_cells = [
        [
            orig_img or Paragraph("Original unavailable", small),
            ovl_img or Paragraph("Overlay unavailable", small),
            skel_img or Paragraph("Skeleton unavailable", small),
        ],
        [
            Paragraph("<b>Original / Rectified Photo</b>", small),
            Paragraph("<b>AI Segmentation Overlay</b>", small),
            Paragraph("<b>Crack Skeletonization</b>", small),
        ],
    ]
    img_tbl = Table(img_cells, colWidths=[58 * mm, 58 * mm, 58 * mm])
    img_tbl.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(img_tbl)

    # 13. Individual Crack Table
    story.append(Paragraph("4. Individual Crack Component Measurements", h_sec))
    if cracks:
        c_rows = [
            ["ID", "Min W (mm)", "Max W (mm)", "Avg W (mm)", "Length (mm)", "Area (mm²)", "Angle", "Branches", "Priority"]
        ]
        for c in cracks:
            c_rows.append(
                [
                    c.crack_label,
                    _fmt(c.min_width_mm) if c.min_width_mm is not None else f"{c.min_width_px}px",
                    _fmt(c.max_width_mm) if c.max_width_mm is not None else f"{c.max_width_px}px",
                    _fmt(c.avg_width_mm) if c.avg_width_mm is not None else f"{c.avg_width_px}px",
                    _fmt(c.length_mm) if c.length_mm is not None else f"{c.length_px}px",
                    _fmt(c.area_mm2) if c.area_mm2 is not None else f"{c.area_px}px²",
                    f"{c.orientation_deg}°",
                    str(c.branch_count),
                    c.priority,
                ]
            )
        c_tbl = Table(
            c_rows,
            colWidths=[14 * mm, 19 * mm, 19 * mm, 19 * mm, 22 * mm, 21 * mm, 16 * mm, 18 * mm, 26 * mm],
        )
        c_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.6),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("ALIGN", (1, 1), (-2, -1), "RIGHT"),
                    ("PADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(c_tbl)
    else:
        story.append(Paragraph("No individual crack components were segmented.", body))

    # 16-23. Comparison, Observations, Algorithm, Limitations, Recommendations, References, Signature, Disclaimer
    if comparison_summary:
        story.append(Paragraph("5. Historical Comparison Summary", h_sec))
        story.append(
            Paragraph(
                f"<b>Trend Status:</b> {comparison_summary.get('trend_status', 'N/A')} | "
                f"<b>Width Delta:</b> {_fmt(comparison_summary.get('deltas', {}).get('max_width_delta_mm'), ' mm')} | "
                f"<b>Length Delta:</b> {_fmt(comparison_summary.get('deltas', {}).get('length_delta_mm'), ' mm')}",
                body,
            )
        )

    story.append(Paragraph("6. Observations, Model Details & Limitations", h_sec))
    obs_text = xml_escape(inspection.notes or "No additional inspector notes recorded.")
    env_text = xml_escape(inspection.environmental_notes or "None recorded.")
    story.append(Paragraph(f"<b>Inspector Notes:</b> {obs_text}", body))
    story.append(Paragraph(f"<b>Environmental Observations:</b> {env_text}", body))
    story.append(
        Paragraph(
            f"<b>AI Engine & Algorithm:</b> Model={xml_escape(str(version.model_name))} ({xml_escape(str(version.model_version))}), "
            f"Mode={xml_escape(str(version.analysis_mode))}, Device={xml_escape(str(version.device_used))}, "
            f"Inference Duration={version.inference_duration_ms:.1f} ms. "
            "Width computed via 2x Euclidean distance transform on interior skeleton pixels; "
            "length computed via NetworkX 8-connected skeleton edge weights.",
            body,
        )
    )
    warns = list(
        dict.fromkeys((version.warnings_json or []) + ((image.quality_warnings_json or []) if image else []))
    )
    if warns:
        escaped_warns = " | ".join(xml_escape(str(w)) for w in warns)
        story.append(Paragraph(f"<b>Recorded Quality & Measurement Warnings:</b> {escaped_warns}", body))

    story.append(
        Paragraph(
            "<b>Measurement Limitations & Recommendations:</b> Surface RGB imagery cannot measure crack depth, "
            "reinforcement corrosion, or internal concrete delamination. Uncalibrated or poorly aligned photographs "
            "should not be used for quantitative crack progression claims. Field verification with a crack width "
            "comparator card / optical crack microscope and qualified structural engineering review are recommended "
            "for Moderate, High, or Review Required findings.",
            body,
        )
    )

    story.append(Paragraph("7. Key Repository & Library References", h_sec))
    story.append(
        Paragraph(
            "CrackQR-ImageAnalysis (Li-Hubing, Apache-2.0); OpenCV (Apache-2.0); PyTorch (BSD-3-Clause); "
            "Scikit-image (BSD-3-Clause); NetworkX (BSD-3-Clause); Ultralytics / SAHI (when configured); "
            "aneysait/crack-detection-yolo, s-du/WhatTheCrack, and Li-Hubing/CrackSegFormer (research references).",
            small,
        )
    )

    story.append(Spacer(1, 10))
    sig_tbl = Table(
        [
            ["Reviewed By (Qualified Structural Engineer):", "____________________________", "Date:", "________________"],
            ["Engineering License / Registration No.:", "____________________________", "Signature:", "________________"],
        ],
        colWidths=[58 * mm, 52 * mm, 20 * mm, 44 * mm],
    )
    sig_tbl.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_MAIN),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(sig_tbl)
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>ENGINEERING DISCLAIMER:</b> CrackSHM is an engineering inspection assistance tool intended for "
            "research, education, and screening documentation. It is NOT an autonomous structural safety certification "
            "system and must never be used alone to certify a structure as safe.",
            small,
        )
    )

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return output_path
