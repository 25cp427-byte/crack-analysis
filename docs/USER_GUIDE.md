# User Guide

## Conducting a Structural Inspection

1. **Print Calibration Marker (Recommended)**: Download and print the 50 mm QR calibration sheet from **New Inspection** or **Reports**. Verify the printed QR square measures **50 mm × 50 mm** using a ruler, and tape it flat onto the concrete surface next to the crack.
2. **Step 1 — Inspection Details**: Enter Project Name, Building/Structure Name, Location, Structural Member ID (use consistent IDs like `COL-B2` for repeat monitoring), Member Type, and Inspector Name.
3. **Step 2 — Capture or Upload**:
   - **Live Camera**: Click **Open Camera**, align perpendicular to the surface keeping the QR marker visible inside the frame, and click **Capture Photo**. (Requires `localhost` or `https://` on mobile Wi-Fi.)
   - **Upload**: Drag-and-drop JPG/PNG/WEBP files or select from your mobile gallery.
4. **Step 3 — Quality & Calibration**:
   - Review blur, brightness, contrast, and resolution warnings.
   - Choose **Mode A (Auto QR)** when the 50 mm QR code is detected, **Mode B (Manual 2-Point / 4-Point)** using a known reference ruler/object, or **Mode C (Uncalibrated)** for pixel-only coverage analysis.
5. **Step 4 — AI Analysis**: Choose SegFormer-B0 (default) or YOLOv8-Seg (if trained weights are installed), select **Standard** or **High-Detail Tiled** mode, and run analysis.
6. **Step 5 — Results, Editing & Export**:
   - Switch between Overlay, Binary Mask, Skeleton, Width Heatmap, Branching, Bounding Boxes, Side-by-Side, and Before/After Slider.
   - Use **Brush (+)**, **Eraser (-)**, **Undo/Redo**, **2-Pt Measure**, and **ROI Box**, then click **Recalculate Measurements** to create a corrected version.
   - Download A4 PDF reports, CSV tables, JSON results, or DXF skeletons.
