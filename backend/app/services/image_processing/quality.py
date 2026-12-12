from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageOps


DEFAULT_QUALITY_THRESHOLDS: Dict[str, float] = {
    "min_blur_laplacian": 60.0,
    "min_brightness": 45.0,
    "max_brightness": 215.0,
    "min_contrast_rms": 22.0,
    "min_resolution_px": 480,
}


def load_and_orient_image(image_path: str | Path) -> Tuple[np.ndarray, int, int, Optional[int]]:
    """Open an image, apply EXIF orientation if present, and return BGR ndarray + metadata."""
    with Image.open(image_path) as pil_img:
        exif_orientation: Optional[int] = None
        try:
            exif = pil_img.getexif()
            if exif:
                exif_orientation = exif.get(274)  # Orientation tag
        except Exception:
            exif_orientation = None

        oriented = ImageOps.exif_transpose(pil_img)
        rgb = oriented.convert("RGB")
        arr = np.array(rgb)
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        h, w = bgr.shape[:2]
        return bgr, w, h, exif_orientation


def create_thumbnail(image_bgr: np.ndarray, dest_path: Path, max_dim: int = 640) -> Path:
    """Save a preview thumbnail without altering the stored original image."""
    h, w = image_bgr.shape[:2]
    scale = min(1.0, max_dim / max(w, h))
    if scale < 1.0:
        resized = cv2.resize(
            image_bgr,
            (max(1, int(w * scale)), max(1, int(h * scale))),
            interpolation=cv2.INTER_AREA,
        )
    else:
        resized = image_bgr
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest_path), resized, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return dest_path


def _usable_marker(quad: np.ndarray, w: int, h: int) -> bool:
    # Reject tiny false positives before they can override a larger reference.
    sides = np.linalg.norm(np.roll(quad, -1, axis=0) - quad, axis=1)
    return cv2.isContourConvex(quad) and float(sides.min()) >= 24.0 and stable_projection(quad, w, h)


def stable_projection(quad: np.ndarray, w: int, h: int) -> bool:
    # A zero projective denominator within the photo makes full-frame warping invalid.
    unit = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
    transform = cv2.getPerspectiveTransform(quad, unit)
    bounds = np.array([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]])
    z = bounds @ transform[2]
    return bool(np.min(z) > 0.1 * np.max(z))


def detect_reference_marker(image_bgr: np.ndarray) -> Tuple[Optional[np.ndarray], Optional[str]]:
    """Detect a square ArUco (DICT_4X4_50 prioritized) or QR reference marker with sub-pixel corners."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)

    h, w = gray.shape[:2]
    # 1. Prioritize ArUco fiducial markers (DICT_4X4_50 IDs 0-3 used in CrackSHM marker sheets)
    if hasattr(cv2, "aruco"):
        aruco_dicts = [
            ("DICT_4X4_50", cv2.aruco.DICT_4X4_50),
            ("DICT_4X4_100", cv2.aruco.DICT_4X4_100),
            ("DICT_5X5_50", cv2.aruco.DICT_5X5_50),
            ("DICT_6X6_50", cv2.aruco.DICT_6X6_50),
        ]
        params = cv2.aruco.DetectorParameters()
        if hasattr(cv2.aruco, "CORNER_REFINE_SUBPIX"):
            params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        for dict_name, dict_id in aruco_dicts:
            try:
                dictionary = cv2.aruco.getPredefinedDictionary(dict_id)
                detector = cv2.aruco.ArucoDetector(dictionary, params)
                for candidate in (gray, clahe):
                    corners, ids, _ = detector.detectMarkers(candidate)
                    if ids is not None and len(corners) > 0:
                        best_idx = int(
                            max(
                                range(len(corners)),
                                key=lambda i: cv2.contourArea(corners[i].reshape(4, 2)),
                            )
                        )
                        quad = corners[best_idx].reshape(4, 2).astype(np.float32)
                        if _usable_marker(quad, w, h):
                            marker_id = int(ids[best_idx][0])
                            return _order_quad_points(quad), f"ArUco {dict_name} (ID {marker_id})"
            except cv2.error:
                continue

    # 2. Fallback: standard QR code detection
    qr_det = cv2.QRCodeDetector()
    scales = [1.0]
    if max(h, w) > 1600:
        scales.append(1200.0 / max(h, w))
    if max(h, w) < 900:
        scales.append(1.5)

    for candidate in (image_bgr, gray, clahe):
        for s in scales:
            img_s = (
                cv2.resize(
                    candidate,
                    (max(64, int(w * s)), max(64, int(h * s))),
                    interpolation=cv2.INTER_AREA if s < 1.0 else cv2.INTER_CUBIC,
                )
                if s != 1.0
                else candidate
            )
            try:
                ok, pts = qr_det.detect(img_s)
                if ok and pts is not None and len(pts) > 0:
                    quad = pts[0].reshape(4, 2).astype(np.float32)
                    quad *= [w / img_s.shape[1], h / img_s.shape[0]]
                    if _usable_marker(quad, w, h):
                        return _order_quad_points(quad), "QR Code"
            except cv2.error:
                continue

    # Finder-pattern detection can recover distant QR codes missed by the default detector.
    if hasattr(cv2, "QRCodeDetectorAruco"):
        alternate = cv2.QRCodeDetectorAruco()
        for candidate in (gray, clahe):
            try:
                ok, pts = alternate.detect(candidate)
            except cv2.error:
                continue
            if ok and pts is not None:
                quad = _order_quad_points(pts[0])
                if _usable_marker(quad, w, h):
                    return quad, "QR Code"

    return None, None


def detect_qr_corners(image_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Backward-compatible wrapper returning detected ArUco or QR marker corners."""
    corners, _ = detect_reference_marker(image_bgr)
    return corners


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 points consistently as [top-left, top-right, bottom-right, bottom-left]."""
    # Circular order avoids assigning the same vertex twice on rotated markers.
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    delta = pts - pts.mean(axis=0)
    ring = pts[np.argsort(np.arctan2(delta[:, 1], delta[:, 0]))]
    return np.roll(ring, -int(np.argmin(ring.sum(axis=1))), axis=0)


def assess_image_quality(
    image_bgr: np.ndarray,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Evaluate blur, exposure, contrast, resolution, QR marker visibility, and distortion."""
    cfg = {**DEFAULT_QUALITY_THRESHOLDS, **(thresholds or {})}
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)

    # Downsample very large images consistently for blur score comparability
    eval_gray = gray
    if max(h, w) > 1600:
        scale = 1600.0 / max(h, w)
        eval_gray = cv2.resize(
            gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )

    blur_laplacian = float(cv2.Laplacian(eval_gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))
    rms_contrast = float(np.std(gray))
    underexposed_pct = float(np.mean(gray < 20) * 100.0)
    overexposed_pct = float(np.mean(gray > 240) * 100.0)

    qr_corners = detect_qr_corners(image_bgr)
    marker_visible = qr_corners is not None
    perspective_skew_ratio: Optional[float] = None

    warnings: List[str] = []
    if blur_laplacian < cfg["min_blur_laplacian"]:
        warnings.append(
            f"Image appears blurry (Laplacian variance {blur_laplacian:.1f} < {cfg['min_blur_laplacian']:.1f})."
        )
    if mean_brightness < cfg["min_brightness"] or underexposed_pct > 35.0:
        warnings.append(
            f"Insufficient lighting / underexposed image (mean brightness {mean_brightness:.1f}/255)."
        )
    if mean_brightness > cfg["max_brightness"] or overexposed_pct > 35.0:
        warnings.append(
            f"Overexposed highlights detected (mean brightness {mean_brightness:.1f}/255)."
        )
    if rms_contrast < cfg["min_contrast_rms"]:
        warnings.append(
            f"Poor contrast (RMS contrast {rms_contrast:.1f} < {cfg['min_contrast_rms']:.1f})."
        )
    if min(w, h) < cfg["min_resolution_px"]:
        warnings.append(
            f"Low image resolution ({w}x{h} px); minimum recommended short side is {int(cfg['min_resolution_px'])} px."
        )

    if marker_visible and qr_corners is not None:
        top_w = float(np.linalg.norm(qr_corners[1] - qr_corners[0]))
        bot_w = float(np.linalg.norm(qr_corners[2] - qr_corners[3]))
        left_h = float(np.linalg.norm(qr_corners[3] - qr_corners[0]))
        right_h = float(np.linalg.norm(qr_corners[2] - qr_corners[1]))
        sides = [s for s in (top_w, bot_w, left_h, right_h) if s > 0]
        if len(sides) == 4:
            perspective_skew_ratio = max(sides) / min(sides)
            if perspective_skew_ratio > 1.25:
                warnings.append(
                    f"Significant perspective distortion detected on reference marker (aspect skew {perspective_skew_ratio:.2f}x); perspective rectification recommended."
                )
    else:
        warnings.append(
            "Reference marker not found. Physical measurement may be unreliable without manual calibration."
        )

    critical_issues = sum(
        [
            blur_laplacian < cfg["min_blur_laplacian"] * 0.6,
            mean_brightness < cfg["min_brightness"] * 0.7,
            rms_contrast < cfg["min_contrast_rms"] * 0.65,
            min(w, h) < 320,
        ]
    )

    if critical_issues > 0:
        status = "poor"
    elif any("blurry" in msg or "lighting" in msg or "Overexposed" in msg or "contrast" in msg or "Low image" in msg for msg in warnings):
        status = "warning"
    else:
        status = "acceptable"

    summary_message = (
        "Image quality acceptable."
        if status == "acceptable" and marker_visible
        else (
            "Image quality acceptable (no automatic QR marker detected; use manual calibration if physical dimensions are needed)."
            if status == "acceptable"
            else warnings[0]
        )
    )

    return {
        "status": status,
        "summary_message": summary_message,
        "marker_visible": marker_visible,
        "marker_corners": qr_corners.tolist() if qr_corners is not None else None,
        "metrics": {
            "width_px": w,
            "height_px": h,
            "blur_laplacian": round(blur_laplacian, 2),
            "mean_brightness": round(mean_brightness, 2),
            "rms_contrast": round(rms_contrast, 2),
            "underexposed_pct": round(underexposed_pct, 2),
            "overexposed_pct": round(overexposed_pct, 2),
            "perspective_skew_ratio": round(perspective_skew_ratio, 3)
            if perspective_skew_ratio is not None
            else None,
        },
        "warnings": warnings,
        "thresholds_used": cfg,
    }
