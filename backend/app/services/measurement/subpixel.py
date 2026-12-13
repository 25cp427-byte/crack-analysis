"""Estimate apparent dark-line width at half contrast in calibrated source coordinates."""
import cv2
import numpy as np


def local_width(image, mask, x, y, scale):
    if scale is None or not np.isfinite(scale) or scale <= 0:
        raise ValueError("A calibrated image is required.")
    h, w = mask.shape
    if image.shape[:2] != mask.shape or not (24 <= x < w-24 and 24 <= y < h-24):
        raise ValueError("Select a point at least 24 pixels inside the aligned image.")
    yy, xx = np.nonzero(mask[y-16:y+17, x-16:x+17])
    pts = np.column_stack((xx-16, yy-16))
    pts = pts[(pts**2).sum(axis=1) <= 256]
    if len(pts) < 12 or (pts**2).sum(axis=1).min() > 9:
        raise ValueError("No sufficiently long crack at this point.")
    vals, axes = np.linalg.eigh(np.cov(pts.T))
    if vals[1] < 4 * vals[0]:
        raise ValueError("Ambiguous crack direction.")
    center = pts.mean(axis=0)
    normal, tangent = axes.T
    origin = normal * (normal @ center)
    gray = cv2.cvtColor(image[y-24:y+25, x-24:x+25], cv2.COLOR_BGR2GRAY)
    offsets = np.arange(-14, 15)
    grid = 24 + origin + np.arange(-10, 11)[:, None, None]*tangent + offsets[:, None]*normal
    if grid.min() < 0 or grid.max() > 48:
        raise ValueError("Profile exceeds the measurement window.")
    profiles = cv2.remap(gray.astype(np.float32), grid.astype(np.float32), None, cv2.INTER_LINEAR)
    widths = []
    for p in profiles:
        k = 10 + int(p[10:19].argmin())
        edges = []
        for sign, bg in [(-1, p[:5]), (1, p[-5:])]:
            contrast = float(np.median(bg) - p[k])
            if contrast < max(10, 3 * np.std(bg)):
                break
            level = p[k] + contrast/2
            for j in range(k+sign, len(p) if sign > 0 else -1, sign):
                if p[j] >= level:
                    frac = (level-p[j-sign]) / (p[j]-p[j-sign])
                    edges.append(j-sign + sign*frac)
                    break
        if len(edges) == 2 and edges[0] < 15 and edges[1] > 13:
            widths.append(edges[1]-edges[0])
    if len(widths) < 11:
        raise ValueError("Insufficient reliable edge pairs.")
    lo, med, hi = np.percentile(widths, [25, 50, 75]) * scale
    return dict(apparent_width_mm=float(med), quartiles_mm=[float(lo), float(hi)],
                profiles=len(widths), scale_mm_per_px=float(scale),
                method="Interpolated half-contrast edges", warning="Optical width only. Blur and shadows can widen the line.")
