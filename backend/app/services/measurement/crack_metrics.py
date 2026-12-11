"""Quantitative crack measurement & visualization engine.

Combines distance-transform crack width estimation (CrackQR-ImageAnalysis concept, Apache-2.0)
with NetworkX skeleton graph lengths, PCA orientation analysis, and connected-component labeling.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
from skimage.measure import label, regionprops

from app.services.skeletonization.graph_analyzer import analyze_skeleton_topology, extract_skeleton


def refine_crack_mask(
    raw_mask: np.ndarray,
    min_component_area_px: int = 16,
    roi_polygon: Optional[List[List[float]]] = None,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """Apply gentle noise filtering (connected-component pruning without heavy morphology that distorts width).

    Returns (refined_mask, valid_roi_mask, preprocessing_params).
    """
    h, w = raw_mask.shape[:2]
    bin_mask = ((raw_mask > 127).astype(np.uint8)) * 255

    valid_roi_mask = np.ones((h, w), dtype=np.uint8) * 255
    if roi_polygon and len(roi_polygon) >= 3:
        roi_canvas = np.zeros((h, w), dtype=np.uint8)
        pts = np.array(roi_polygon, dtype=np.int32).reshape((-1, 1, 2))
        cv2.fillPoly(roi_canvas, [pts], 255)
        valid_roi_mask = roi_canvas
        bin_mask = cv2.bitwise_and(bin_mask, valid_roi_mask)

    # Remove tiny isolated speckle noise (< min_component_area_px) without eroding crack widths
    labeled = label(bin_mask > 0, connectivity=2)
    cleaned = np.zeros((h, w), dtype=np.uint8)
    for prop in regionprops(labeled):
        if prop.area >= min_component_area_px:
            cleaned[labeled == prop.label] = 255

    params = {
        "min_component_area_px": min_component_area_px,
        "morphological_erosion_applied": False,
        "morphological_dilation_applied": False,
        "roi_applied": bool(roi_polygon and len(roi_polygon) >= 3),
        "valid_roi_pixels": int(np.count_nonzero(valid_roi_mask)),
    }
    return cleaned, valid_roi_mask, params


def _classify_orientation(angle_deg: float, branch_count: int, junction_count: int) -> Tuple[str, str]:
    """Classify dominant orientation and visible geometric crack pattern.

    Angle convention: 0 deg = horizontal (along +x axis), 90 deg = vertical,
    measured in [0, 180) counter-clockwise in image plane or folded to [0, 90] inclination.
    """
    if junction_count >= 3 or branch_count >= 5:
        pattern = "Network / Map-like"
    elif junction_count >= 1 or branch_count >= 2:
        pattern = "Branching"
    else:
        pattern = None

    # Fold orientation to [0, 90] inclination from horizontal
    inclination = abs(angle_deg)
    if inclination > 90.0:
        inclination = 180.0 - inclination

    if inclination <= 22.5:
        orient_cls = "Horizontal"
    elif inclination >= 67.5:
        orient_cls = "Vertical"
    else:
        orient_cls = "Diagonal"

    if pattern is None:
        pattern = orient_cls
    elif junction_count >= 2:
        orient_cls = "Mixed / Irregular"

    return orient_cls, pattern


def _pca_orientation(coords_yx: np.ndarray) -> Tuple[float, float]:
    """Compute dominant orientation angle in [0, 180) degrees and anisotropy ratio via PCA."""
    if len(coords_yx) < 3:
        return 0.0, 0.0
    xy = coords_yx[:, ::-1].astype(np.float64)
    centered = xy - np.mean(xy, axis=0)
    cov = np.cov(centered, rowvar=False)
    eigvals, eigvecs = np.linalg.eigh(cov)
    idx = int(np.argmax(eigvals))
    major_vec = eigvecs[:, idx]
    minor_val = max(1e-9, float(eigvals[1 - idx]))
    anisotropy = float(eigvals[idx]) / minor_val
    angle = float(np.degrees(np.arctan2(major_vec[1], major_vec[0])))
    if angle < 0:
        angle += 180.0
    return round(angle % 180.0, 2), anisotropy


def measure_cracks(
    mask: np.ndarray,
    valid_roi_mask: np.ndarray,
    scale_mm_per_px: Optional[float] = None,
    instance_confidences: Optional[List[float]] = None,
    precision: int = 2,
) -> Dict[str, Any]:
    """Compute per-component and aggregate crack metrics using distance transforms, skeletonization, and NetworkX."""
    h, w = mask.shape[:2]
    bin_mask = ((mask > 127).astype(np.uint8)) * 255
    valid_roi_px = max(1, int(np.count_nonzero(valid_roi_mask)))
    total_area_px = int(np.count_nonzero(bin_mask))
    coverage_pct = round((total_area_px / valid_roi_px) * 100.0, 4)

    if total_area_px == 0:
        return {
            "crack_count": 0,
            "network_count": 0,
            "min_width_px": None,
            "max_width_px": None,
            "avg_width_px": None,
            "median_width_px": None,
            "total_length_px": 0.0,
            "total_area_px": 0,
            "min_width_mm": None,
            "max_width_mm": None,
            "avg_width_mm": None,
            "median_width_mm": None,
            "total_length_mm": 0.0 if scale_mm_per_px else None,
            "total_area_mm2": 0.0 if scale_mm_per_px else None,
            "crack_coverage_pct": 0.0,
            "dominant_angle_deg": None,
            "geometric_pattern": "None detected",
            "components": [],
            "skeleton_mask": np.zeros((h, w), dtype=np.uint8),
            "dist_transform": np.zeros((h, w), dtype=np.float32),
            "all_endpoints": [],
            "all_junctions": [],
            "warnings": ["No crack regions detected in segmentation mask."],
        }

    # Distance transform on binary mask (distance from crack pixel to nearest background pixel)
    dist_transform = cv2.distanceTransform(bin_mask, cv2.DIST_L2, 5)
    full_skeleton = extract_skeleton(bin_mask)

    # Connected component labeling (8-connectivity groups connected crack networks)
    labeled = label(bin_mask > 0, connectivity=2)
    props = sorted(regionprops(labeled), key=lambda p: p.area, reverse=True)

    components: List[Dict[str, Any]] = []
    all_widths_px: List[float] = []
    all_endpoints: List[List[int]] = []
    all_junctions: List[List[int]] = []
    total_length_px = 0.0
    total_branches = 0
    total_junctions = 0
    global_warnings: List[str] = []

    for idx, prop in enumerate(props, start=1):
        min_r, min_c, max_r, max_c = prop.bbox
        comp_mask = ((labeled[min_r:max_r, min_c:max_c] == prop.label).astype(np.uint8)) * 255
        comp_skel = full_skeleton[min_r:max_r, min_c:max_c].copy()
        comp_skel[comp_mask == 0] = 0
        comp_dist = dist_transform[min_r:max_r, min_c:max_c]

        topo = analyze_skeleton_topology(comp_skel)
        interior_mask = topo["interior_mask"]

        # Local crack width ~ 2 * distance_to_boundary along interior skeleton pixels
        if np.any(interior_mask):
            widths_px = (2.0 * comp_dist[interior_mask]).astype(np.float64)
            width_reliable = True
        else:
            # Very short crack or stub where all skeleton pixels are endpoints/junctions
            skel_pts = comp_skel > 0
            if np.any(skel_pts):
                widths_px = (2.0 * comp_dist[skel_pts]).astype(np.float64)
            else:
                widths_px = np.array([float(np.max(comp_dist) * 2.0)], dtype=np.float64)
            width_reliable = False

        widths_px = widths_px[widths_px > 0]
        if widths_px.size == 0:
            widths_px = np.array([1.0], dtype=np.float64)

        min_w_px = float(np.min(widths_px))
        max_w_px = float(np.max(widths_px))
        avg_w_px = float(np.mean(widths_px))
        med_w_px = float(np.median(widths_px))
        all_widths_px.extend(widths_px.tolist())

        # Sample width profile along skeleton (up to 40 evenly spaced samples)
        profile_vals = widths_px
        if len(profile_vals) > 40:
            step_idx = np.linspace(0, len(profile_vals) - 1, 40, dtype=int)
            profile_vals = profile_vals[step_idx]
        width_profile = [
            round(float(v * scale_mm_per_px), precision) if scale_mm_per_px else round(float(v), 2)
            for v in profile_vals
        ]

        length_px = float(topo["total_length_px"])
        total_length_px += length_px
        area_px = int(prop.area)

        angle_deg, anisotropy = _pca_orientation(prop.coords)
        ep_count = len(topo["endpoints"])
        jn_count = len(topo["junctions"])
        br_count = int(topo["branch_count"])
        total_branches += br_count
        total_junctions += jn_count

        all_endpoints.extend([[x + min_c, y + min_r] for (x, y) in topo["endpoints"]])
        all_junctions.extend([[x + min_c, y + min_r] for (x, y) in topo["junctions"]])

        orient_cls, pattern = _classify_orientation(angle_deg, br_count, jn_count)

        comp_warnings: List[str] = []
        if not width_reliable:
            comp_warnings.append("Width sampled at endpoints/junctions due to short segment length.")
        if avg_w_px < 2.0:
            comp_warnings.append(
                f"Sub-2px crack width ({avg_w_px:.2f} px); close to image spatial resolution limit."
            )
        if jn_count >= 2 or anisotropy < 3.0:
            comp_warnings.append(
                "Orientation angle may be ambiguous due to crack branching or low aspect anisotropy."
            )

        def _mm(val: float) -> Optional[float]:
            return round(val * scale_mm_per_px, precision) if scale_mm_per_px else None

        conf_val = None
        if instance_confidences and idx - 1 < len(instance_confidences):
            conf_val = round(float(instance_confidences[idx - 1]), 4)

        components.append(
            {
                "crack_label": f"C-{idx:02d}",
                "component_index": idx,
                "min_width_px": round(min_w_px, 2),
                "max_width_px": round(max_w_px, 2),
                "avg_width_px": round(avg_w_px, 2),
                "median_width_px": round(med_w_px, 2),
                "min_width_mm": _mm(min_w_px),
                "max_width_mm": _mm(max_w_px),
                "avg_width_mm": _mm(avg_w_px),
                "median_width_mm": _mm(med_w_px),
                "length_px": round(length_px, 2),
                "length_mm": _mm(length_px),
                "area_px": area_px,
                "area_mm2": round(area_px * (scale_mm_per_px ** 2), precision)
                if scale_mm_per_px
                else None,
                "orientation_deg": angle_deg,
                "orientation_class": orient_cls,
                "geometric_pattern": pattern,
                "endpoint_count": ep_count,
                "junction_count": jn_count,
                "branch_count": br_count,
                "confidence": conf_val,
                "bbox": [int(min_c), int(min_r), int(max_c - min_c), int(max_r - min_r)],
                "centroid": [round(float(prop.centroid[1]), 1), round(float(prop.centroid[0]), 1)],
                "warnings": comp_warnings,
                "width_profile": width_profile,
            }
        )

    agg_min_w_px = float(np.min(all_widths_px)) if all_widths_px else None
    agg_max_w_px = float(np.max(all_widths_px)) if all_widths_px else None
    agg_avg_w_px = float(np.mean(all_widths_px)) if all_widths_px else None
    agg_med_w_px = float(np.median(all_widths_px)) if all_widths_px else None

    if agg_avg_w_px is not None and agg_avg_w_px < 2.0:
        global_warnings.append(
            "One or more cracks are thinner than 2 pixels; higher-resolution close-up imaging is advised."
        )
    if scale_mm_per_px is None:
        global_warnings.append(
            "Image is uncalibrated: physical crack dimensions (mm / mm²) are unavailable."
        )

    all_coords = np.argwhere(bin_mask > 0)
    dom_angle, _ = _pca_orientation(all_coords)
    _, dom_pattern = _classify_orientation(dom_angle, total_branches, total_junctions)
    if len(components) > 1 and total_junctions >= 2:
        dom_pattern = "Network / Map-like"

    def _agg_mm(val: Optional[float]) -> Optional[float]:
        if val is None or scale_mm_per_px is None:
            return None
        return round(val * scale_mm_per_px, precision)

    return {
        "crack_count": len(components),
        "network_count": len(components),
        "min_width_px": round(agg_min_w_px, 2) if agg_min_w_px is not None else None,
        "max_width_px": round(agg_max_w_px, 2) if agg_max_w_px is not None else None,
        "avg_width_px": round(agg_avg_w_px, 2) if agg_avg_w_px is not None else None,
        "median_width_px": round(agg_med_w_px, 2) if agg_med_w_px is not None else None,
        "total_length_px": round(total_length_px, 2),
        "total_area_px": total_area_px,
        "min_width_mm": _agg_mm(agg_min_w_px),
        "max_width_mm": _agg_mm(agg_max_w_px),
        "avg_width_mm": _agg_mm(agg_avg_w_px),
        "median_width_mm": _agg_mm(agg_med_w_px),
        "total_length_mm": _agg_mm(total_length_px),
        "total_area_mm2": round(total_area_px * (scale_mm_per_px ** 2), precision)
        if scale_mm_per_px
        else None,
        "crack_coverage_pct": coverage_pct,
        "dominant_angle_deg": dom_angle,
        "geometric_pattern": dom_pattern,
        "components": components,
        "skeleton_mask": full_skeleton,
        "dist_transform": dist_transform,
        "all_endpoints": all_endpoints,
        "all_junctions": all_junctions,
        "warnings": global_warnings,
    }


def render_visualizations(
    source_bgr: np.ndarray,
    mask: np.ndarray,
    skeleton_mask: np.ndarray,
    dist_transform: np.ndarray,
    components: List[Dict[str, Any]],
    endpoints: List[List[int]],
    junctions: List[List[int]],
    output_dir: Path,
    prefix: str,
) -> Dict[str, str]:
    """Generate overlay, binary mask, width heatmap, skeleton, branching, and bbox visualization images."""
    output_dir.mkdir(parents=True, exist_ok=True)
    h, w = source_bgr.shape[:2]
    bin_mask = mask > 127

    # 1. Segmentation overlay (red/orange crack mask blended on original)
    overlay = source_bgr.copy()
    tint = np.zeros_like(source_bgr)
    tint[:, :] = (46, 58, 184)  # BGR for #B83A2E
    alpha = 0.55
    overlay[bin_mask] = cv2.addWeighted(source_bgr, 1.0 - alpha, tint, alpha, 0)[bin_mask]
    overlay_path = output_dir / f"{prefix}_overlay.png"
    cv2.imwrite(str(overlay_path), overlay)

    # 2. Width heatmap visualization (distance transform mapped with JET on background)
    if np.max(dist_transform) > 0:
        norm_dist = cv2.normalize(dist_transform, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8UC1)
        heatmap_full = cv2.applyColorMap(norm_dist, cv2.COLORMAP_JET)
    else:
        heatmap_full = np.zeros_like(source_bgr)
    width_vis = cv2.addWeighted(source_bgr, 0.35, np.zeros_like(source_bgr), 0.65, 0)
    width_vis[bin_mask] = heatmap_full[bin_mask]
    # Mark max width location
    if np.max(dist_transform) > 0:
        max_yx = np.unravel_index(np.argmax(dist_transform), dist_transform.shape)
        rad = max(2, int(round(dist_transform[max_yx])))
        cv2.circle(width_vis, (int(max_yx[1]), int(max_yx[0])), rad, (255, 255, 255), 2)
    heatmap_path = output_dir / f"{prefix}_width_heatmap.png"
    cv2.imwrite(str(heatmap_path), width_vis)

    # 3. Skeleton visualization on dimmed background
    skel_vis = cv2.addWeighted(source_bgr, 0.40, np.zeros_like(source_bgr), 0.60, 0)
    skel_dilated = cv2.dilate(skeleton_mask, np.ones((2, 2), np.uint8), iterations=1)
    skel_vis[skel_dilated > 0] = (0, 230, 255)  # crisp yellow-cyan line in BGR
    skeleton_vis_path = output_dir / f"{prefix}_skeleton_vis.png"
    cv2.imwrite(str(skeleton_vis_path), skel_vis)

    # 4. Branching visualization (skeleton + green endpoints + red junctions)
    branch_vis = skel_vis.copy()
    r_dot = max(3, min(8, int(min(h, w) / 180)))
    for x, y in endpoints:
        cv2.circle(branch_vis, (int(x), int(y)), r_dot, (75, 190, 60), -1)
    for x, y in junctions:
        cv2.circle(branch_vis, (int(x), int(y)), r_dot + 1, (58, 58, 220), -1)
    branch_vis_path = output_dir / f"{prefix}_branch_vis.png"
    cv2.imwrite(str(branch_vis_path), branch_vis)

    # 5. Bounding boxes & crack ID labels
    bbox_vis = overlay.copy()
    font_scale = max(0.45, min(1.0, min(h, w) / 900.0))
    for comp in components:
        x, y, bw, bh = comp["bbox"]
        cv2.rectangle(bbox_vis, (x, y), (x + bw, y + bh), (235, 165, 45), 2)
        cv2.putText(
            bbox_vis,
            comp["crack_label"],
            (x, max(18, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
    bbox_vis_path = output_dir / f"{prefix}_bbox_vis.png"
    cv2.imwrite(str(bbox_vis_path), bbox_vis)

    return {
        "overlay_path": str(overlay_path),
        "width_heatmap_path": str(heatmap_path),
        "skeleton_vis_path": str(skeleton_vis_path),
        "branch_vis_path": str(branch_vis_path),
        "bbox_vis_path": str(bbox_vis_path),
    }
