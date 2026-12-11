"""Multi-inspection structural health monitoring comparison engine.

Validates calibration compatibility, checks visual image alignment via ORB feature homography,
and applies uncertainty-aware change thresholds before reporting progression.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import numpy as np


def assess_image_alignment(img_a_path: Optional[str], img_b_path: Optional[str]) -> Dict[str, Any]:
    """Estimate geometric correspondence between two inspection photos using ORB + RANSAC homography."""
    if not img_a_path or not img_b_path or not Path(img_a_path).is_file() or not Path(img_b_path).is_file():
        return {"method": "unavailable", "score": 0.0, "aligned": False, "inliers": 0}

    a = cv2.imread(img_a_path, cv2.IMREAD_GRAYSCALE)
    b = cv2.imread(img_b_path, cv2.IMREAD_GRAYSCALE)
    if a is None or b is None:
        return {"method": "unavailable", "score": 0.0, "aligned": False, "inliers": 0}

    # Resize to max 800 px for fast ORB descriptor matching
    def _down(img):
        h, w = img.shape[:2]
        s = min(1.0, 800.0 / max(h, w))
        return cv2.resize(img, (int(w * s), int(h * s))) if s < 1.0 else img

    a_s = _down(a)
    b_s = _down(b)

    orb = cv2.ORB_create(nfeatures=1000)
    kp1, des1 = orb.detectAndCompute(a_s, None)
    kp2, des2 = orb.detectAndCompute(b_s, None)
    if des1 is None or des2 is None or len(kp1) < 8 or len(kp2) < 8:
        return {"method": "ORB-RANSAC", "score": 0.0, "aligned": False, "inliers": 0}

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = sorted(bf.match(des1, des2), key=lambda m: m.distance)
    good = [m for m in matches[:80] if m.distance < 62]
    if len(good) < 8:
        return {
            "method": "ORB-RANSAC",
            "score": round(len(good) / 40.0, 3),
            "aligned": False,
            "inliers": len(good),
        }

    src_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    _, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
    inliers = int(mask.sum()) if mask is not None else 0
    score = round(min(1.0, inliers / max(12.0, len(good))), 3)
    return {
        "method": "ORB-RANSAC",
        "score": score,
        "aligned": inliers >= 10 and score >= 0.35,
        "inliers": inliers,
    }


def compare_inspection_versions(
    base_insp: Any,
    base_ver: Any,
    target_insp: Any,
    target_ver: Any,
) -> Dict[str, Any]:
    """Compare two analysis versions of a structural member with strict comparability checks."""
    alignment = assess_image_alignment(
        base_ver.source_image_path,
        target_ver.source_image_path,
    )

    same_member = (
        base_insp.member_code.strip().lower() == target_insp.member_code.strip().lower()
    )
    both_calibrated = bool(base_ver.is_calibrated and target_ver.is_calibrated)

    if not same_member:
        return {
            "comparable": False,
            "trend_status": "Insufficient comparable data",
            "alignment": alignment,
            "warnings": [
                f"Inspections belong to different structural members ({base_insp.member_code} vs {target_insp.member_code})."
            ],
            "deltas": {},
        }

    if not both_calibrated:
        return {
            "comparable": False,
            "trend_status": "Insufficient comparable data",
            "alignment": alignment,
            "warnings": [
                "One or both inspections are uncalibrated; physical crack growth cannot be determined without mm/px calibration."
            ],
            "deltas": {
                "coverage_delta_pct": round(
                    (target_ver.crack_coverage_pct or 0.0) - (base_ver.crack_coverage_pct or 0.0), 4
                )
            },
        }

    # Estimate pixel measurement uncertainty (~1.0 px in mm)
    unc_mm = max(base_ver.scale_mm_per_px or 0.0, target_ver.scale_mm_per_px or 0.0) * 1.25

    base_w = base_ver.max_width_mm or 0.0
    targ_w = target_ver.max_width_mm or 0.0
    width_delta = round(targ_w - base_w, 3)

    base_l = base_ver.total_length_mm or 0.0
    targ_l = target_ver.total_length_mm or 0.0
    length_delta = round(targ_l - base_l, 3)

    base_a = base_ver.total_area_mm2 or 0.0
    targ_a = target_ver.total_area_mm2 or 0.0
    area_delta = round(targ_a - base_a, 3)

    cov_delta = round((target_ver.crack_coverage_pct or 0.0) - (base_ver.crack_coverage_pct or 0.0), 4)

    warnings = []
    if not alignment["aligned"]:
        warnings.append(
            "Camera framing / viewpoint differs significantly between photographs (low ORB alignment inliers); interpret deltas cautiously."
        )

    # Determine trend accounting for calibration uncertainty
    length_unc = max(unc_mm * 5.0, 2.0)
    if not alignment["aligned"] and abs(width_delta) < unc_mm * 2.0:
        trend = "Review required"
    elif width_delta > unc_mm or length_delta > length_unc:
        trend = "Potential increase"
    elif width_delta < -unc_mm or length_delta < -length_unc:
        trend = "Potential decrease"
    else:
        trend = "No significant change detected"

    return {
        "comparable": True,
        "trend_status": trend,
        "alignment": alignment,
        "uncertainty_width_mm": round(unc_mm, 3),
        "warnings": warnings,
        "deltas": {
            "max_width_delta_mm": width_delta,
            "avg_width_delta_mm": round((target_ver.avg_width_mm or 0.0) - (base_ver.avg_width_mm or 0.0), 3),
            "length_delta_mm": length_delta,
            "area_delta_mm2": area_delta,
            "coverage_delta_pct": cov_delta,
            "priority_from": base_ver.inspection_priority,
            "priority_to": target_ver.inspection_priority,
        },
    }
