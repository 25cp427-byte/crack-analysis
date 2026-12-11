import React from "react";

export const AboutPage: React.FC = () => {
  return (
    <div className="space-y-4 max-w-4xl mx-auto">
      <div className="eng-card p-5 space-y-2">
        <h2 className="text-base font-semibold">AI-Driven Crack Identification for Intelligent Structural Health Monitoring</h2>
        <div className="text-xs text-[#64748B]">Application: CrackSHM — Structural Inspection System</div>
        <p className="text-xs text-[#1F2937] leading-relaxed pt-1">
          CrackSHM is a research-oriented structural engineering web application developed to assist civil engineering
          inspectors, students, and researchers with quantitative surface crack documentation across concrete walls,
          beams, columns, slabs, bridges, foundations, buildings, and concrete pavements.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">Core Engineering Capabilities</h3>
          <ul className="text-xs text-[#1F2937] space-y-1 list-disc pl-4">
            <li>Live device camera integration (MediaDevices API) & EXIF-aware full-resolution upload</li>
            <li>OpenCV image quality screening (blur, lighting, contrast, resolution, marker check)</li>
            <li>50 mm QR perspective rectification, manual 2-point scale, and 4-point homography</li>
            <li>Local SegFormer-B0 and optional YOLOv8-Seg + SAHI high-detail crack segmentation</li>
            <li>Distance-transform crack width, NetworkX skeleton length, branching & PCA orientation</li>
            <li>Interactive browser mask correction with version preservation & recalculation</li>
            <li>Multi-inspection member comparison & A4 engineering PDF / CSV / JSON / DXF exports</li>
          </ul>
        </div>

        <div className="eng-card p-4 space-y-2">
          <h3 className="text-sm font-semibold">Engineering Scope & Safety Disclaimer</h3>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            CrackSHM is strictly an <b>engineering inspection assistance tool</b>. Single-view RGB photography cannot
            measure crack depth, subsurface delamination, rebar corrosion, or load-bearing capacity.
          </p>
          <p className="text-xs text-[#1F2937] leading-relaxed">
            Configurable screening priority thresholds are intended for educational and screening triage only. Never
            certify a building or structural member as structurally safe solely from photograph analysis.
          </p>
        </div>
      </div>
    </div>
  );
};
