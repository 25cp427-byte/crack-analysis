import React from "react";

export const MethodologyPage: React.FC = () => {
  return (
    <div className="space-y-5 max-w-5xl mx-auto">
      <div className="eng-card p-5 space-y-2">
        <h2 className="text-base font-semibold">Engineering Methodology & Processing Architecture</h2>
        <p className="text-xs text-[#64748B] leading-relaxed">
          This guide explains the computer vision, deep learning, calibration, and graph-geometry algorithms implemented
          in CrackSHM for structural concrete crack inspection and viva-voce presentation.
        </p>
      </div>

      {/* Pipeline SVG Diagram */}
      <div className="eng-card p-5 space-y-3">
        <h3 className="text-sm font-semibold">1. End-to-End Image Processing Pipeline</h3>
        <div className="overflow-x-auto">
          <svg viewBox="0 0 980 120" className="w-full min-w-[760px] h-28">
            {[
              "1. EXIF Orient",
              "2. Quality Check",
              "3. QR / Manual Calib",
              "4. AI SegFormer / YOLO",
              "5. Mask Refine",
              "6. Skeleton + Graph",
              "7. Width & Priority",
              "8. A4 PDF Report",
            ].map((step, i) => {
              const x = 10 + i * 121;
              return (
                <g key={step}>
                  <rect x={x} y={24} width={106} height={52} rx={5} fill="#203647" />
                  <text x={x + 53} y={54} textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="600">
                    {step}
                  </text>
                  {i < 7 && (
                    <line x1={x + 106} y1={50} x2={x + 121} y2={50} stroke="#315D78" strokeWidth={2.5} />
                  )}
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">2. Structural Health Monitoring & Crack Identification</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            Structural Health Monitoring (SHM) systematically tracks structural condition over time. Surface crack
            width, length, orientation, and branching provide early indicators of reinforcement corrosion, shrinkage,
            thermal movement, or overload. CrackSHM assists field inspectors with repeatable quantitative documentation.
          </p>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">3. Classification vs. Detection vs. Segmentation</h3>
          <ul className="text-xs text-[#1F2937] space-y-1 list-disc pl-4">
            <li><b>Image Classification</b>: Assigns one label to the whole photo (cannot measure crack size).</li>
            <li><b>Object Detection</b>: Draws bounding boxes around cracks (cannot separate crack width from background).</li>
            <li><b>Pixel-Level Segmentation</b>: Labels every pixel as crack or concrete, enabling width, length, and area calculation.</li>
          </ul>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">4. SegFormer & YOLOv8-Seg Engines</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            <b>SegFormer-B0</b> (adapted from CrackQR-ImageAnalysis, Apache-2.0) uses a hierarchical MixVisionTransformer
            encoder and lightweight MLP decode head to produce dense pixel probabilities on 512×512 concrete patches.
            <b>YOLOv8-Seg</b> (via Ultralytics) provides optional instance-level crack masks when crack-specific weights
            are trained and installed.
          </p>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">5. High-Detail Overlapping Tiled Inference (SAHI)</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            Standard resizing shrinks 4000×3000 photos down to 512 px, erasing hairline cracks (&lt;0.3 mm). High-detail
            mode slices the full-resolution image into overlapping patches (default 512 px with 25% overlap) and blends
            predictions via a 2D cosine Hann window (SegFormer) or SAHI instance merging (YOLOv8-Seg).
          </p>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">6. OpenCV Perspective Rectification & 50 mm Calibration</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            Tilted camera angles foreshorten cracks non-uniformly. Placing a square 50 mm QR calibration marker coplanar
            with the crack allows OpenCV to detect the four marker corners, compute a 3×3 planar homography matrix{" "}
            <code>H</code>, warp the photograph onto a fronto-parallel plane, and establish an isotropic physical scale:
          </p>
          <div className="p-2 bg-[#F5F6F8] border border-[#DCE1E7] rounded text-xs font-mono">
            Scale (mm/px) = L_physical_mm / L_reference_px
          </div>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">7. Crack Width, Skeletonization & NetworkX Graph Length</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            After removing tiny isolated noise without eroding crack widths, <code>cv2.distanceTransform</code> computes
            the Euclidean distance <code>d(p)</code> from each crack pixel to the nearest boundary. Local width along
            interior skeleton pixels (excluding endpoints, junctions, and borders) is:
          </p>
          <div className="p-2 bg-[#F5F6F8] border border-[#DCE1E7] rounded text-xs font-mono space-y-1">
            <div>Width(p) [mm] = 2 × d(p) × Scale</div>
            <div>Length [mm] = (N_ortho + √2 · N_diag) × Scale</div>
            <div>Area [mm²] = N_mask_pixels × Scale²</div>
          </div>
          <p className="text-xs text-[#64748B]">
            NetworkX builds an 8-connected skeleton graph, identifies endpoints (degree 1) and junctions (degree ≥ 3),
            prunes redundant diagonal staircase chords, and sums unique undirected edge lengths.
          </p>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">8. Orientation (PCA), Priority & Monitoring</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            Principal Component Analysis (PCA) of crack coordinates yields the dominant eigenvector angle in [0°, 180°).
            Inspection priority uses configurable educational screening thresholds gated by calibration and image quality.
            Historical monitoring checks member ID consistency, calibration compatibility, ORB-RANSAC alignment, and
            pixel uncertainty before reporting progression.
          </p>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">9. Key Technical Limitations</h3>
          <ul className="text-xs text-[#1F2937] space-y-1 list-disc pl-4">
            <li>Crack depth cannot be measured from an ordinary single RGB photograph.</li>
            <li>Physical dimensions require a coplanar reference marker or known-length manual calibration.</li>
            <li>Cracks narrower than ~2 pixels are limited by camera sensor spatial resolution.</li>
            <li>CrackSHM is an inspection aid and cannot certify overall structural safety.</li>
          </ul>
        </div>
      </div>
    </div>
  );
};
