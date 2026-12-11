# Technical Limitations & Scope Boundaries

1. **No Crack Depth Estimation**: A single ordinary 2D RGB photograph contains no depth/subsurface geometry; crack depth is always reported as `Unavailable` unless provided by external ultrasonic/core testing.
2. **Calibration Dependency**: Physical dimensions (mm, mm²) are strictly unavailable unless an automatic QR marker or manual physical reference calibration is provided coplanar with the crack.
3. **Out-of-Plane Perspective Error**: If the reference marker or manual two-point ruler is not on the same plane as the crack, or if Mode B two-point calibration is used on a heavily tilted photograph, physical scale accuracy degrades.
4. **Spatial Resolution Floor**: Cracks thinner than ~2 pixels (e.g., <0.2 mm when 1 px = 0.1 mm) approach sensor aliasing limits and are flagged with reliability warnings.
5. **Domain Shift & Surface Artifacts**: Dark stains, form-tie lines, spalling shadows, or wet concrete can trigger false positives; users should inspect overlays and apply the browser Brush/Eraser correction tools when needed.
6. **YOLOv8-Seg Optionality**: Because no permissively licensed YOLOv8 crack segmentation weights were shipped by the referenced repositories, YOLOv8-Seg requires user-trained weights (`models/yolov8/best.pt`).
7. **Not a Safety Certification Tool**: Screening priority categories (`Low`, `Moderate`, `High`, `Review required`) are configurable educational rules, not certified building-code safety determinations.
