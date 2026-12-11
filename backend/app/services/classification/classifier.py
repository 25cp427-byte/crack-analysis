"""Configurable engineering inspection priority classifier.

Clearly distinguishes visible geometric crack patterns from inspection screening priorities.
Configured demonstration thresholds are educational screening rules, NOT certified safety standards.
"""

from typing import Any, Dict, List, Optional


DEFAULT_RULES = {
    "disclaimer": (
        "Configurable educational screening rules for university engineering demonstration. "
        "NOT certified structural safety standards."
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


def classify_component_priority(
    comp: Dict[str, Any],
    is_calibrated: bool,
    quality_status: str,
    rules: Optional[Dict[str, Any]] = None,
) -> str:
    cfg = {**DEFAULT_RULES, **(rules or {})}
    if not is_calibrated and cfg.get("require_calibration_for_priority", True):
        return "Unclassified"
    if quality_status == "poor" and cfg.get("require_acceptable_quality", False):
        return "Review required"

    max_w_mm = comp.get("max_width_mm")
    length_mm = comp.get("length_mm")
    branches = int(comp.get("branch_count", 0))
    avg_w_px = comp.get("avg_width_px") or 0.0

    if max_w_mm is None:
        return "Unclassified"

    # Sub-pixel / border-limited measurement reliability check
    if avg_w_px < float(cfg.get("min_reliable_width_px", 2.0)) and max_w_mm >= float(cfg["high_min_width_mm"]):
        return "Review required"

    if max_w_mm >= float(cfg["high_min_width_mm"]):
        return "High"
    if (
        max_w_mm > float(cfg["low_max_width_mm"])
        or (length_mm is not None and length_mm > float(cfg["moderate_max_length_mm"]))
        or branches >= int(cfg["branching_escalation_count"])
    ):
        return "Moderate"
    return "Low"


def classify_inspection_priority(
    metrics: Dict[str, Any],
    components: List[Dict[str, Any]],
    is_calibrated: bool,
    quality_status: str,
    member_type: str = "",
    rules: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    cfg = {**DEFAULT_RULES, **(rules or {})}
    reasons: List[str] = []

    if metrics.get("crack_count", 0) == 0:
        if quality_status == "poor":
            return {
                "priority": "Review required",
                "requires_review": True,
                "reasons": [
                    "No cracks detected, but image quality is poor; manual re-capture or review is required."
                ],
                "rules_used": cfg,
            }
        return {
            "priority": "Low",
            "requires_review": False,
            "reasons": ["No crack segments detected in analyzed region."],
            "rules_used": cfg,
        }

    # Assign per-component priority
    priorities = []
    for comp in components:
        cp = classify_component_priority(comp, is_calibrated, quality_status, cfg)
        comp["priority"] = cp
        priorities.append(cp)

    if not is_calibrated:
        reasons.append(
            "Image is uncalibrated; physical crack width/length cannot be verified against screening thresholds."
        )
        return {
            "priority": "Review required",
            "requires_review": True,
            "reasons": reasons,
            "rules_used": cfg,
        }

    if quality_status == "poor":
        reasons.append(
            "Image quality assessment flagged poor quality (blur, exposure, or contrast); human review required."
        )

    if "High" in priorities:
        overall = "High"
        reasons.append(
            f"Maximum calibrated crack width ({metrics.get('max_width_mm')} mm) meets or exceeds "
            f"high-priority screening threshold ({cfg['high_min_width_mm']} mm)."
        )
    elif "Moderate" in priorities:
        overall = "Moderate"
        reasons.append(
            f"Crack width ({metrics.get('max_width_mm')} mm), length ({metrics.get('total_length_mm')} mm), "
            f"or branching falls within moderate screening band."
        )
    elif "Review required" in priorities:
        overall = "Review required"
        reasons.append("Measurement reliability flags require human engineering review.")
    else:
        overall = "Low"
        reasons.append(
            f"All detected cracks remain below {cfg['low_max_width_mm']} mm under screening rules."
        )

    # Escalate review flag on primary load-bearing members with diagonal/branching cracks
    requires_review = quality_status == "poor" or overall in ("High", "Review required")
    if member_type in ("Column", "Beam", "Bridge Deck / Girder", "Foundation") and overall == "Moderate":
        reasons.append(f"Member type '{member_type}' warrants scheduled follow-up monitoring.")

    return {
        "priority": overall,
        "requires_review": requires_review,
        "reasons": reasons,
        "rules_used": cfg,
    }
