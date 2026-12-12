"""Calibration and perspective rectification module.

Inspired by and adapted from CrackQR-ImageAnalysis (Apache-2.0, Li-Hubing)
using OpenCV homography and planar scale geometry.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
import qrcode
from PIL import Image, ImageDraw, ImageFont

from app.services.image_processing.quality import (
    stable_projection,
    detect_reference_marker,
    _order_quad_points,
)


def calibrate_automatic_qr(
    image_bgr: np.ndarray,
    reference_size_mm: float,
    output_rectified_path: Path,
    manual_corners: Optional[List[List[float]]] = None,
) -> Dict[str, Any]:
    """Detect a square ArUco (DICT_4X4_50) or QR marker, apply perspective homography, and compute mm/px."""
    if reference_size_mm <= 0:
        raise ValueError("reference_size_mm must be positive.")

    marker_label = "Manual Corners"
    if manual_corners and len(manual_corners) == 4:
        src_corners = _order_quad_points(np.array(manual_corners, dtype=np.float32))
    else:
        detected, detected_label = detect_reference_marker(image_bgr)
        if detected is None:
            return {
                "status": "failed",
                "mode": "automatic_qr",
                "error": (
                    "Automatic marker calibration failed: no reliable ArUco or QR marker found. Try a closer, straight-on photo. "
                    "Use manual calibration or uncalibrated mode."
                ),
            }
        src_corners = detected
        marker_label = detected_label or "Reference Marker"

    # Target square side length preserves the highest local pixel density of the marker
    side_lengths = [
        float(np.linalg.norm(src_corners[1] - src_corners[0])),
        float(np.linalg.norm(src_corners[2] - src_corners[1])),
        float(np.linalg.norm(src_corners[3] - src_corners[2])),
        float(np.linalg.norm(src_corners[0] - src_corners[3])),
    ]
    target_side_px = max(side_lengths)
    if not stable_projection(src_corners, image_bgr.shape[1], image_bgr.shape[0]):
        return {"status": "failed", "mode": "automatic_qr",
                "error": "Unstable perspective. Retake straight on or use a known reference distance."}
    if target_side_px < 12.0:
        return {
            "status": "failed",
            "mode": "automatic_qr",
            "error": "Detected QR marker is too small in pixels for reliable calibration.",
        }

    rectified_bgr, valid_mask, out_w, out_h, dst_corners = _warp_full_image_to_rect(
        image_bgr, src_corners, target_side_px, target_side_px
    )
    # Exclude the detected marker square itself from crack segmentation & coverage area
    cv2.fillPoly(valid_mask, [dst_corners.astype(np.int32).reshape(-1, 1, 2)], 0)
    output_rectified_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_rectified_path), rectified_bgr)
    valid_mask_path = output_rectified_path.with_name(f"{output_rectified_path.stem}_valid.png")
    cv2.imwrite(str(valid_mask_path), valid_mask)

    # Rectification may downsample the full frame to fit the 6000 px limit.
    target_side_px = float(np.linalg.norm(dst_corners[1] - dst_corners[0]))
    scale_mm_per_px = reference_size_mm / target_side_px
    skew_ratio = max(side_lengths) / max(1e-6, min(side_lengths))

    return {
        "status": "calibrated",
        "mode": "automatic_qr",
        "reference_size_mm": float(reference_size_mm),
        "reference_px_distance": round(target_side_px, 3),
        "scale_mm_per_px": float(scale_mm_per_px),
        "marker_corners": src_corners.tolist(),
        "rectified_corners": dst_corners.tolist(),
        "perspective_applied": True,
        "rectified_image_path": str(output_rectified_path),
        "rectified_width_px": out_w,
        "rectified_height_px": out_h,
        "marker_label": marker_label,
        "notes": (
            f"{marker_label} detected and perspective rectified to a {target_side_px:.1f}x{target_side_px:.1f} px square "
            f"(marker side skew ratio {skew_ratio:.2f}x)."
        ),
        "limitations": (
            "Assumes the printed reference marker sits coplanar with the crack surface and its black-square side "
            f"measures exactly {reference_size_mm:.1f} mm."
        ),
    }


def calibrate_manual_two_point(
    image_bgr: np.ndarray,
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    reference_size_mm: float,
) -> Dict[str, Any]:
    """Compute planar scale mm/px from two user-selected reference points."""
    if reference_size_mm <= 0:
        raise ValueError("reference_size_mm must be positive.")
    h, w = image_bgr.shape[:2]
    dist_px = float(np.hypot(p2[0] - p1[0], p2[1] - p1[1]))
    if dist_px < 2.0:
        raise ValueError("Selected reference points are too close (< 2 pixels).")

    scale_mm_per_px = reference_size_mm / dist_px
    return {
        "status": "calibrated",
        "mode": "manual_two_point",
        "reference_size_mm": float(reference_size_mm),
        "reference_px_distance": round(dist_px, 3),
        "scale_mm_per_px": float(scale_mm_per_px),
        "marker_corners": [[p1[0], p1[1]], [p2[0], p2[1]]],
        "perspective_applied": False,
        "rectified_image_path": None,
        "rectified_width_px": w,
        "rectified_height_px": h,
        "notes": f"Manual 2-point scale: {reference_size_mm:.2f} mm / {dist_px:.2f} px = {scale_mm_per_px:.5f} mm/px.",
        "limitations": (
            "No perspective correction applied. Accurate only when the camera optical axis is approximately "
            "perpendicular to the crack surface plane."
        ),
    }


def calibrate_manual_four_point(
    image_bgr: np.ndarray,
    corners: List[List[float]],
    width_mm: float,
    height_mm: float,
    output_rectified_path: Path,
) -> Dict[str, Any]:
    """Apply 4-point planar perspective rectification using a rectangular reference of known W x H mm."""
    if width_mm <= 0 or height_mm <= 0:
        raise ValueError("Known rectangular dimensions width_mm and height_mm must be positive.")
    if len(corners) != 4:
        raise ValueError("Exactly 4 ordered corners are required.")

    src_corners = _order_quad_points(np.array(corners, dtype=np.float32))
    area = cv2.contourArea(src_corners)
    if not stable_projection(src_corners, image_bgr.shape[1], image_bgr.shape[0]):
        raise ValueError("Unstable perspective. Check the corners or retake straight on.")
    if area < 100.0:
        raise ValueError("Selected quadrilateral area is too small for perspective rectification.")

    top_w = float(np.linalg.norm(src_corners[1] - src_corners[0]))
    bot_w = float(np.linalg.norm(src_corners[2] - src_corners[3]))
    left_h = float(np.linalg.norm(src_corners[3] - src_corners[0]))
    right_h = float(np.linalg.norm(src_corners[2] - src_corners[1]))

    px_per_mm = max(max(top_w, bot_w) / width_mm, max(left_h, right_h) / height_mm)
    target_w_px = width_mm * px_per_mm
    target_h_px = height_mm * px_per_mm

    rectified_bgr, valid_mask, out_w, out_h, dst_corners = _warp_full_image_to_rect(
        image_bgr, src_corners, target_w_px, target_h_px
    )
    output_rectified_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_rectified_path), rectified_bgr)
    valid_mask_path = output_rectified_path.with_name(f"{output_rectified_path.stem}_valid.png")
    cv2.imwrite(str(valid_mask_path), valid_mask)

    target_w_px = float(np.linalg.norm(dst_corners[1] - dst_corners[0]))
    scale_mm_per_px = width_mm / target_w_px
    return {
        "status": "calibrated",
        "mode": "manual_four_point",
        "reference_size_mm": float(width_mm),
        "reference_px_distance": round(target_w_px, 3),
        "scale_mm_per_px": float(scale_mm_per_px),
        "marker_corners": src_corners.tolist(),
        "rectified_corners": dst_corners.tolist(),
        "perspective_applied": True,
        "rectified_image_path": str(output_rectified_path),
        "rectified_width_px": out_w,
        "rectified_height_px": out_h,
        "notes": (
            f"4-point perspective rectification applied using {width_mm:.1f}x{height_mm:.1f} mm reference "
            f"(scale {scale_mm_per_px:.5f} mm/px)."
        ),
        "limitations": (
            "Assumes the four selected points form a true planar rectangle of known physical dimensions "
            "coplanar with the concrete crack."
        ),
    }


def _warp_full_image_to_rect(
    image_bgr: np.ndarray,
    src_corners: np.ndarray,
    target_w_px: float,
    target_h_px: float,
) -> Tuple[np.ndarray, np.ndarray, int, int, np.ndarray]:
    """Warp the entire image using a perspective transform anchored to the reference rectangle."""
    h, w = image_bgr.shape[:2]
    tl_x, tl_y = float(src_corners[0][0]), float(src_corners[0][1])

    dst_initial = np.array(
        [
            [tl_x, tl_y],
            [tl_x + target_w_px, tl_y],
            [tl_x + target_w_px, tl_y + target_h_px],
            [tl_x, tl_y + target_h_px],
        ],
        dtype=np.float32,
    )
    M_init = cv2.getPerspectiveTransform(src_corners, dst_initial)

    img_bounds = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32).reshape(-1, 1, 2)
    transformed_bounds = cv2.perspectiveTransform(img_bounds, M_init).reshape(-1, 2)

    min_x = float(np.min(transformed_bounds[:, 0]))
    min_y = float(np.min(transformed_bounds[:, 1]))
    max_x = float(np.max(transformed_bounds[:, 0]))
    max_y = float(np.max(transformed_bounds[:, 1]))

    out_w = int(np.ceil(max_x - min_x))
    out_h = int(np.ceil(max_y - min_y))

    # Guard against extreme homography blow-up on degenerate user input
    max_dim = 6000
    if max(out_w, out_h) > max_dim:
        shrink = max_dim / max(out_w, out_h)
        target_w_px *= shrink
        target_h_px *= shrink
        dst_initial = np.array(
            [
                [tl_x, tl_y],
                [tl_x + target_w_px, tl_y],
                [tl_x + target_w_px, tl_y + target_h_px],
                [tl_x, tl_y + target_h_px],
            ],
            dtype=np.float32,
        )
        M_init = cv2.getPerspectiveTransform(src_corners, dst_initial)
        transformed_bounds = cv2.perspectiveTransform(img_bounds, M_init).reshape(-1, 2)
        min_x = float(np.min(transformed_bounds[:, 0]))
        min_y = float(np.min(transformed_bounds[:, 1]))
        max_x = float(np.max(transformed_bounds[:, 0]))
        max_y = float(np.max(transformed_bounds[:, 1]))
        out_w = int(np.ceil(max_x - min_x))
        out_h = int(np.ceil(max_y - min_y))

    dst_shifted = dst_initial - np.array([[min_x, min_y]], dtype=np.float32)
    M_final = cv2.getPerspectiveTransform(src_corners, dst_shifted)
    rectified = cv2.warpPerspective(
        image_bgr, M_final, (max(1, out_w), max(1, out_h)), flags=cv2.INTER_LINEAR
    )
    src_valid = np.full((h, w), 255, dtype=np.uint8)
    valid_mask = cv2.warpPerspective(
        src_valid, M_final, (max(1, out_w), max(1, out_h)), flags=cv2.INTER_NEAREST
    )
    valid_mask = cv2.erode(valid_mask, np.ones((9, 9), dtype=np.uint8), iterations=1)
    return rectified, valid_mask, max(1, out_w), max(1, out_h), dst_shifted


def generate_printable_aruco_sheet_pdf(output_path: Path, size_mm: float = 50.0) -> Path:
    """Generate an exact physical-scale A4 PDF calibration sheet with DICT_4X4_50 ArUco markers (IDs 0-3)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas

    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = rl_canvas.Canvas(str(output_path), pagesize=A4)
    page_w, page_h = A4

    c.setFont("Helvetica-Bold", 13)
    c.drawString(
        20 * mm,
        page_h - 18 * mm,
        f"CrackSHM Calibration Markers — {size_mm:.0f} mm black square (DICT_4X4_50)",
    )
    c.setFont("Helvetica", 9)
    c.drawString(
        20 * mm,
        page_h - 24 * mm,
        "PRINT AT 100% / ACTUAL SIZE (disable Fit-to-Page). Check the 100 mm bar with a ruler before inspection.",
    )

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    tmp_dir = output_path.parent
    marker_ids = [0, 1, 2, 3]
    px_res = 600

    # Arrange 2x2 grid for 50 mm markers or 4x3 grid for <=25 mm close-up markers
    cols = 2 if size_mm > 30 else 4
    rows = 2 if size_mm > 30 else 3
    spacing_x = (170.0 / cols) * mm
    spacing_y = (size_mm + 22.0) * mm
    start_x = 20 * mm
    start_y = page_h - 38 * mm - size_mm * mm

    for r in range(rows):
        for col in range(cols):
            mid = marker_ids[(r * cols + col) % len(marker_ids)]
            marker_arr = cv2.aruco.generateImageMarker(dictionary, mid, px_res)
            tmp_png = tmp_dir / f"_tmp_aruco_{mid}.png"
            cv2.imwrite(str(tmp_png), marker_arr)

            x = start_x + col * spacing_x
            y = start_y - r * spacing_y
            c.drawImage(str(tmp_png), x, y, width=size_mm * mm, height=size_mm * mm)
            c.setFont("Helvetica", 8)
            c.drawString(x, y - 4.5 * mm, f"ID {mid}: {size_mm:.0f} mm black-square side")

    # 100 mm verification check bar at bottom
    bar_x = 55 * mm
    bar_y = 26 * mm
    c.setLineWidth(2.5)
    c.line(bar_x, bar_y, bar_x + 100 * mm, bar_y)
    c.setLineWidth(0.8)
    for tick_mm in range(0, 101, 10):
        tx = bar_x + tick_mm * mm
        c.line(tx, bar_y, tx, bar_y + (4 * mm if tick_mm % 50 == 0 else 2.5 * mm))
    c.setFont("Helvetica", 8.5)
    c.drawCentredString(bar_x + 50 * mm, bar_y - 5 * mm, "100 mm verification check bar (confirm with physical ruler)")

    c.showPage()
    c.save()
    return output_path


def generate_printable_qr_marker(output_path: Path, size_mm: float = 50.0, marker_type: str = "aruco") -> Path:
    """Generate a high-DPI (300 DPI) printable calibration sheet for ArUco DICT_4X4_50 (default) or QR."""
    dpi = 300
    mm_to_px = dpi / 25.4
    marker_px = int(round(size_mm * mm_to_px))

    if marker_type == "aruco" and hasattr(cv2, "aruco"):
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        cols = 2
        gap_px = int(round(18 * mm_to_px))
        margin_px = int(round(18 * mm_to_px))
        canvas_w = margin_px * 2 + marker_px * cols + gap_px
        canvas_h = int(round((size_mm * 2 + 75) * mm_to_px))
        sheet = Image.new("RGB", (canvas_w, canvas_h), "white")
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default()
        draw.text(
            (margin_px, int(round(7 * mm_to_px))),
            f"CrackSHM Reference Markers — {size_mm:.0f} mm black square (DICT_4X4_50 @ 300 DPI)",
            fill=(32, 54, 71),
            font=font,
        )
        for idx in range(4):
            r, col = divmod(idx, 2)
            m_arr = cv2.aruco.generateImageMarker(dictionary, idx, marker_px)
            m_img = Image.fromarray(m_arr).convert("RGB")
            mx = margin_px + col * (marker_px + gap_px)
            my = int(round(18 * mm_to_px)) + r * (marker_px + gap_px)
            sheet.paste(m_img, (mx, my))
            draw.text((mx, my + marker_px + 6), f"ID {idx}: {size_mm:.0f} mm square", fill=(31, 41, 55), font=font)

        bar_len_mm = 100.0 if size_mm >= 40 else 50.0
        bar_px = int(round(bar_len_mm * mm_to_px))
        bar_x = margin_px
        bar_y = canvas_h - int(round(14 * mm_to_px))
        draw.line([(bar_x, bar_y), (bar_x + bar_px, bar_y)], fill=(31, 41, 55), width=4)
        draw.text((bar_x, bar_y + 8), f"{bar_len_mm:.0f} mm check bar (verify with ruler)", fill=(71, 85, 105), font=font)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(str(output_path), dpi=(dpi, dpi))
        return output_path

    canvas_w = int(round(120 * mm_to_px))
    canvas_h = int(round(115 * mm_to_px))
    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=0,
    )
    qr.add_data(f"CRACKSHM-CAL-{int(size_mm)}MM")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_img = qr_img.resize((marker_px, marker_px), Image.Resampling.NEAREST)

    sheet = Image.new("RGB", (canvas_w, canvas_h), "white")
    draw = ImageDraw.Draw(sheet)

    qr_x = (canvas_w - marker_px) // 2
    qr_y = int(round(18 * mm_to_px))
    sheet.paste(qr_img, (qr_x, qr_y))

    draw.rectangle(
        [qr_x - 1, qr_y - 1, qr_x + marker_px, qr_y + marker_px], outline=(100, 116, 139), width=1
    )

    bar_y = qr_y + marker_px + int(round(12 * mm_to_px))
    draw.line([(qr_x, bar_y), (qr_x + marker_px, bar_y)], fill=(31, 41, 55), width=3)
    for mm_tick in range(0, int(size_mm) + 1, 10):
        tx = qr_x + int(round(mm_tick * mm_to_px))
        tick_h = 18 if mm_tick % 50 == 0 else 10
        draw.line([(tx, bar_y - tick_h), (tx, bar_y + 4)], fill=(31, 41, 55), width=2)

    font = ImageFont.load_default()
    draw.text(
        (int(round(10 * mm_to_px)), int(round(6 * mm_to_px))),
        f"CrackSHM Reference Marker ({size_mm:.0f} mm x {size_mm:.0f} mm @ 300 DPI)",
        fill=(32, 54, 71),
        font=font,
    )
    draw.text(
        (qr_x, bar_y + 12),
        f"Verify QR square & ruler bar = {size_mm:.0f} mm with physical ruler before inspection.",
        fill=(71, 85, 105),
        font=font,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(output_path), dpi=(dpi, dpi))
    return output_path
