import React, { useCallback, useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import {
  FileText,
  Download,
  RefreshCw,
  AlertTriangle,
  Info,
} from "lucide-react";
import { api } from "../services/api";
import { AnalysisResultsResponse, CrackMeasurementItem } from "../types";
import { PriorityBadge } from "../components/PriorityBadge";
import { MaskEditorCanvas } from "../components/MaskEditorCanvas";

export const ResultsPage: React.FC = () => {
  const { id } = useParams<{ id?: string }>();
  const [targetId, setTargetId] = useState<string | null>(id || null);
  const [data, setData] = useState<AnalysisResultsResponse | null>(null);
  const [selectedCrack, setSelectedCrack] = useState<CrackMeasurementItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [reanalysing, setReanalysing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [versionId, setVersionId] = useState<number | undefined>(undefined);

  useEffect(() => {
    if (id) {
      setTargetId(id);
      setVersionId(undefined);
    } else {
      api
        .listInspections({ page: 1, page_size: 1 })
        .then((res) => {
          if (res.items.length > 0) setTargetId(res.items[0].id);
          else setLoading(false);
        })
        .catch((e) => {
          setErrorMsg(e.message);
          setLoading(false);
        });
    }
  }, [id]);

  const loadResults = useCallback(async () => {
    if (!targetId) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await api.getResults(targetId, versionId);
      setData(res);
      setSelectedCrack(null);
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  }, [targetId, versionId]);

  useEffect(() => {
    loadResults();
  }, [loadResults]);

  const handleSaveMask = async (maskB64: string, roiPoly: number[][] | null) => {
    if (!targetId) return;
    setSaving(true);
    setErrorMsg(null);
    try {
      const res = await api.updateMask(targetId, maskB64, roiPoly);
      setVersionId(res.version_id);
      await loadResults();
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleReanalyse = async () => {
    if (!targetId) return;
    setReanalysing(true);
    setErrorMsg(null);
    try {
      await api.startAnalysis(targetId, {});
      const poll = async () => {
        const st = await api.getAnalysisStatus(targetId);
        if (st.status === "completed") {
          setReanalysing(false);
          setVersionId(undefined);
          await loadResults();
          return;
        }
        if (st.status === "failed") {
          setReanalysing(false);
          setErrorMsg(st.error_message || "Re-analysis failed.");
          return;
        }
        setTimeout(poll, 900);
      };
      setTimeout(poll, 700);
    } catch (err: any) {
      setReanalysing(false);
      setErrorMsg(err.message);
    }
  };

  if (loading) {
    return <div className="text-sm text-[#64748B] py-10">Loading analysis results...</div>;
  }

  if (!targetId || !data) {
    return (
      <div className="eng-card p-8 text-center space-y-3">
        <h2 className="text-base font-semibold">No Analysis Results Selected</h2>
        <p className="text-sm text-[#64748B]">Create a new inspection or pick a completed record from History.</p>
        <div className="flex justify-center gap-2">
          <Link to="/inspections/new" className="btn-primary px-4 py-2 text-xs">
            New Inspection
          </Link>
          <Link to="/history" className="btn-secondary px-4 py-2 text-xs">
            Inspection History
          </Link>
        </div>
      </div>
    );
  }

  const { inspection, version, versions, cracks, visualizations } = data;
  const cacheBust = version ? `&v=${version.id}` : "";

  return (
    <div className="space-y-4">
      {/* Header Bar */}
      <div className="eng-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold">{inspection.id}</h2>
            <PriorityBadge priority={version?.inspection_priority || inspection.priority} />
            {version?.is_manually_corrected && (
              <span className="px-2 py-0.5 text-[11px] font-medium rounded bg-[#EAF4EE] text-[#36754B] border border-[#BBD9C6]">
                Manually Corrected (v{version.version_number})
              </span>
            )}
          </div>
          <div className="text-xs text-[#64748B] mt-0.5">
            {inspection.building_name} • {inspection.inspection_location} • Member:{" "}
            <b>{inspection.member_code}</b> ({inspection.member_type}) • Inspector: {inspection.inspector_name}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {versions.length > 1 && (
            <select
              className="eng-input w-auto text-xs py-1"
              value={version?.id || ""}
              onChange={(e) => setVersionId(Number(e.target.value))}
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  v{v.version_number} ({v.is_manually_corrected ? "Manual Edit" : "AI"})
                  {v.is_current ? " — Current" : ""}
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            disabled={reanalysing}
            onClick={handleReanalyse}
            className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${reanalysing ? "animate-spin" : ""}`} />
            <span>{reanalysing ? "Re-analysing..." : "Re-run AI"}</span>
          </button>

          <a
            href={`/api/inspections/${inspection.id}/report/pdf`}
            className="btn-primary px-3 py-1.5 text-xs flex items-center gap-1.5"
          >
            <FileText className="w-3.5 h-3.5" /> PDF Report
          </a>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded border border-[#E8B7B7] bg-[#FBECEC] text-[#B83A3A] text-xs">
          {errorMsg}
        </div>
      )}

      {!version ? (
        <div className="eng-card p-6 text-sm text-[#64748B]">
          This inspection has not been analysed yet (Status: {inspection.status}).
        </div>
      ) : (
        <>
          {/* Summary Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5">
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Crack Count</div>
              <div className="text-lg font-semibold mt-0.5">{version.crack_count}</div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Max Width</div>
              <div className="text-lg font-semibold mt-0.5">
                {version.max_width_mm !== null ? `${version.max_width_mm} mm` : `${version.max_width_px ?? "N/A"} px`}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Avg Width</div>
              <div className="text-lg font-semibold mt-0.5">
                {version.avg_width_mm !== null ? `${version.avg_width_mm} mm` : `${version.avg_width_px ?? "N/A"} px`}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Total Length</div>
              <div className="text-lg font-semibold mt-0.5">
                {version.total_length_mm !== null ? `${version.total_length_mm} mm` : `${version.total_length_px} px`}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Total Area</div>
              <div className="text-lg font-semibold mt-0.5">
                {version.total_area_mm2 !== null ? `${version.total_area_mm2} mm²` : `${version.total_area_px} px²`}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Crack Coverage</div>
              <div className="text-lg font-semibold mt-0.5">{version.crack_coverage_pct.toFixed(2)}%</div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Calibration</div>
              <div className="text-xs font-semibold mt-1 capitalize">
                {version.is_calibrated ? `${version.calibration_mode}` : "Uncalibrated"}
              </div>
              {version.scale_mm_per_px && (
                <div className="text-[10px] text-[#64748B]">{version.scale_mm_per_px.toFixed(4)} mm/px</div>
              )}
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Crack Depth</div>
              <div className="text-xs font-semibold mt-1 text-[#64748B]">Unavailable</div>
              <div className="text-[10px] text-[#64748B]">Single RGB image</div>
            </div>
          </div>

          {/* Warnings */}
          {version.warnings && version.warnings.length > 0 && (
            <div className="p-3 rounded border border-[#E8D0A7] bg-[#FBF4E8] text-xs text-[#926116] flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                {version.warnings.map((w, idx) => (
                  <div key={idx}>{w}</div>
                ))}
              </div>
            </div>
          )}

          {/* Interactive Canvas Workspace */}
          <MaskEditorCanvas
            sourceUrl={`${visualizations.source}${cacheBust}`}
            maskUrl={`${visualizations.mask}${cacheBust}`}
            skeletonUrl={`${visualizations.skeleton_mask}${cacheBust}`}
            widthHeatmapUrl={`${visualizations.width_heatmap}${cacheBust}`}
            branchVisUrl={`${visualizations.branch_vis}${cacheBust}`}
            bboxVisUrl={`${visualizations.bbox_vis}${cacheBust}`}
            overlayUrl={`${visualizations.overlay}${cacheBust}`}
            imageWidth={version.width_px || inspection.image?.width_px || 1000}
            imageHeight={version.height_px || inspection.image?.height_px || 1000}
            scaleMmPerPx={version.scale_mm_per_px || null}
            selectedCrack={selectedCrack}
            onSaveCorrectedMask={handleSaveMask}
            saving={saving}
          />

          {/* Detailed Crack Component Table */}
          <div className="eng-card overflow-hidden">
            <div className="px-4 py-3 border-b border-[#DCE1E7] flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold">Detailed Crack Component Measurements</h3>
                <p className="text-xs text-[#64748B]">
                  Click any row to highlight that crack component on the canvas above. Pattern: {version.geometric_pattern}{" "}
                  (Dominant angle: {version.dominant_angle_deg ?? "N/A"}°)
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5 text-xs">
                <a href={`/api/inspections/${inspection.id}/export/csv`} className="btn-secondary px-2.5 py-1 flex items-center gap-1">
                  <Download className="w-3 h-3" /> CSV
                </a>
                <a href={`/api/inspections/${inspection.id}/export/json`} className="btn-secondary px-2.5 py-1 flex items-center gap-1">
                  <Download className="w-3 h-3" /> JSON
                </a>
                <a href={`/api/inspections/${inspection.id}/export/dxf`} className="btn-secondary px-2.5 py-1 flex items-center gap-1">
                  <Download className="w-3 h-3" /> DXF Skeleton
                </a>
                <a href={`${visualizations.overlay}${cacheBust}`} download className="btn-secondary px-2.5 py-1">
                  Annotated PNG
                </a>
                <a href={`${visualizations.mask}${cacheBust}`} download className="btn-secondary px-2.5 py-1">
                  Binary Mask
                </a>
                <a href={`${visualizations.skeleton_vis}${cacheBust}`} download className="btn-secondary px-2.5 py-1">
                  Skeleton PNG
                </a>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F5F6F8] text-[#64748B] border-b border-[#DCE1E7]">
                  <tr>
                    <th className="py-2 px-3">Crack ID</th>
                    <th className="py-2 px-3">Min Width</th>
                    <th className="py-2 px-3">Max Width</th>
                    <th className="py-2 px-3">Avg Width</th>
                    <th className="py-2 px-3">Length</th>
                    <th className="py-2 px-3">Area</th>
                    <th className="py-2 px-3">Orientation</th>
                    <th className="py-2 px-3">Branches / Junc</th>
                    <th className="py-2 px-3">Confidence</th>
                    <th className="py-2 px-3">Priority</th>
                    <th className="py-2 px-3">Warnings</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DCE1E7]">
                  {cracks.length === 0 ? (
                    <tr>
                      <td colSpan={11} className="py-6 text-center text-[#64748B]">
                        No crack components segmented. Use the Brush tool above if fine cracks were missed.
                      </td>
                    </tr>
                  ) : (
                    cracks.map((c) => {
                      const active = selectedCrack?.id === c.id;
                      return (
                        <tr
                          key={c.id}
                          onClick={() => setSelectedCrack(active ? null : c)}
                          className={`cursor-pointer ${active ? "bg-amber-50" : "hover:bg-slate-50"}`}
                        >
                          <td className="py-2 px-3 font-semibold">{c.crack_label}</td>
                          <td className="py-2 px-3">
                            {c.min_width_mm !== null ? `${c.min_width_mm} mm` : `${c.min_width_px} px`}
                          </td>
                          <td className="py-2 px-3 font-medium">
                            {c.max_width_mm !== null ? `${c.max_width_mm} mm` : `${c.max_width_px} px`}
                          </td>
                          <td className="py-2 px-3">
                            {c.avg_width_mm !== null ? `${c.avg_width_mm} mm` : `${c.avg_width_px} px`}
                          </td>
                          <td className="py-2 px-3">
                            {c.length_mm !== null ? `${c.length_mm} mm` : `${c.length_px} px`}
                          </td>
                          <td className="py-2 px-3">
                            {c.area_mm2 !== null ? `${c.area_mm2} mm²` : `${c.area_px} px²`}
                          </td>
                          <td className="py-2 px-3">
                            {c.orientation_deg}° ({c.orientation_class})
                          </td>
                          <td className="py-2 px-3">
                            {c.branch_count} br / {c.junction_count} jn
                          </td>
                          <td className="py-2 px-3">
                            {c.confidence !== null ? `${(c.confidence * 100).toFixed(1)}%` : "N/A"}
                          </td>
                          <td className="py-2 px-3">
                            <PriorityBadge priority={c.priority} />
                          </td>
                          <td className="py-2 px-3 text-[#64748B] max-w-xs">
                            {c.warnings.length > 0 ? c.warnings.join(" ") : "None"}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Model & Engineering Metadata Footer */}
          <div className="eng-card p-3.5 text-xs text-[#64748B] flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <Info className="w-4 h-4 text-[#315D78]" />
              <span>
                Model: <b>{version.model_name}</b> ({version.model_version}) • Mode: <b>{version.analysis_mode}</b> •
                Device: <b>{version.device_used}</b> • Inference: <b>{version.inference_duration_ms.toFixed(1)} ms</b>
              </span>
            </div>
            <span>
              Mean AI Confidence:{" "}
              {version.confidence_available &&
              version.mean_confidence !== null &&
              version.mean_confidence !== undefined
                ? `${(version.mean_confidence * 100).toFixed(1)}%`
                : "N/A"}
            </span>
          </div>
        </>
      )}
    </div>
  );
};
