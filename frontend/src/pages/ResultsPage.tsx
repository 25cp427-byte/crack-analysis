import { bestSnapshot } from "../components/ValidationSummary";
import React, { useCallback, useEffect, useRef, useState } from "react";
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

function formatMeasurement(
  metric: number | null,
  pixels: number | null,
  squared = false,
): string {
  if (metric != null) return `${metric} ${squared ? "mm²" : "mm"}`;
  if (pixels != null) return `${pixels} ${squared ? "px²" : "px"}`;
  return "N/A";
}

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

  const [activeModels, setActiveModels] = useState<string[]>([]);
  const [snapshot, setSnapshot] = useState<any>(null);
  useEffect(() => {
    api.modelsStatus().then(res => { setActiveModels(Object.keys(res.models)); setSnapshot(bestSnapshot(res.models)); }).catch(() => setSnapshot(null));
  }, []);
  const [refresh, setRefresh] = useState(0);
  const generation = useRef(0);
  const requestId = useRef(0);
  useEffect(() => {
    const token = ++generation.current;
    setReanalysing(false);
    setData(null);
    setLoading(true);
    setTargetId(id || null);
    setVersionId(undefined);
    setErrorMsg(null);
    if (!id) {
      api
        .listInspections({ page: 1, page_size: 1, analyzed_only: 1 })
        .then((res) => {
          if (token !== generation.current) return;
          if (res.items.length > 0) setTargetId(res.items[0].id);
          else setLoading(false);
        })
        .catch((e) => {
          if (token !== generation.current) return;
          setErrorMsg(e.message);
          setLoading(false);
        });
    }
    return () => { generation.current++; requestId.current++; };
  }, [id]);

  const loadResults = useCallback(async () => {
    if (!targetId) return;
    const seq = ++requestId.current;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await api.getResults(targetId, versionId);
      if (seq !== requestId.current) return;
      setData(res);
      setSelectedCrack(null);
    } catch (err: any) {
      if (seq !== requestId.current) return;
      setData(null);
      setErrorMsg(err.message);
    } finally {
      if (seq === requestId.current) setLoading(false);
    }
  }, [targetId, versionId]);

  useEffect(() => {
    loadResults();
  }, [loadResults, refresh]);

  const handleSaveMask = async (maskB64: string, roiPoly: number[][] | null, reference?: { points: number[][]; distance_mm: number }) => {
    if (!targetId) return;
    setSaving(true);
    setErrorMsg(null);
    try {
      const res = await api.updateMask(targetId, maskB64, roiPoly, data?.version?.id, reference);
      setVersionId(res.version_id);
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleReanalyse = async (mode?: string, useSnapshot = false) => {
    const current = data?.version;
    if (!targetId || !current) return;
    const token = generation.current;
    setReanalysing(true);
    setErrorMsg(null);
    try {
      const params = current.preprocessing_params ?? {};
      await api.startAnalysis(targetId, {
        model_name: useSnapshot ? snapshot.model_id : current.model_name,
        analysis_mode: mode ?? current.analysis_mode,
        patch_size: params.patch_size,
        patch_overlap: params.patch_overlap,
        seg_threshold: useSnapshot ? snapshot.seg_threshold : params.seg_threshold,
      });
      while (token === generation.current) {
        await new Promise(resolve => setTimeout(resolve, 900));
        if (token !== generation.current) return;
        const st = await api.getAnalysisStatus(targetId);
        if (token !== generation.current) return;
        if (st.status === "completed") {
          setVersionId(undefined);
          setRefresh(x => x + 1);
          return;
        }
        if (st.status === "failed") throw new Error(st.error_message || "Re-analysis failed.");
      }
    } catch (err: any) {
      if (token === generation.current) setErrorMsg(err.message);
    } finally {
      if (token === generation.current) setReanalysing(false);
    }
  };

  if (loading) {
    return <div className="text-sm text-[#64748B] py-10">Loading analysis results...</div>;
  }

  if (!targetId || !data) {
    return (
      <div className="eng-card p-8 text-center space-y-3">
        <h2 className="text-base font-semibold">No Analysis Results Selected</h2>
        {errorMsg && <p role="alert">{errorMsg}</p>}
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
  const historical = versions.some(v => v.id === version?.id && !v.is_current);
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
              aria-label="Analysis version" disabled={saving || reanalysing}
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

          {version && <>
          {snapshot && !historical && version.model_name !== snapshot.model_id && (
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs"
              title="Create a new Standard analysis version with the best saved synthetic validation score"
              disabled={reanalysing || saving}
              onClick={() => handleReanalyse("standard", true)}>
              Run CrackSHM Epoch {snapshot.validation.epoch}
            </button>
          )}
          {activeModels.includes(version.model_name) && <>
          {version.model_name.includes("segformer") && !historical && (
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs"
              disabled={reanalysing || saving}
              title="Create a new analysis version with an additional review layer"
              onClick={() => handleReanalyse("hairline")}>
              Run Hairline Review
            </button>
          )}
          <button
            type="button"
            disabled={reanalysing || saving}
            onClick={() => handleReanalyse()}
            className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${reanalysing ? "animate-spin" : ""}`} />
            <span>{reanalysing ? "Re-analysing..." : "Re-run AI"}</span>
          </button>
          </>}

          <a
            href={`/api/inspections/${inspection.id}/report/pdf?version_id=${version.id}`}
            className="btn-primary px-3 py-1.5 text-xs flex items-center gap-1.5"
          >
            <FileText className="w-3.5 h-3.5" /> PDF Report
          </a>
          </>}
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
          {!version.is_calibrated && (
            <div className="eng-card p-4 text-sm">
              <strong>Pixel measurements (uncalibrated)</strong>
              <p>{historical ? "Open the current version to calibrate." :
                "Select 2-Pt Measure. Mark a known distance on the same flat surface as the crack, then enter its length in mm. Use a straight-on photo. If no distance is known, retake the photo with a ruler or marker."}</p>
            </div>
          )}
          {/* Summary Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-4 min-[1450px]:grid-cols-8 gap-2.5">
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Crack Count</div>
              <div className="text-lg font-semibold mt-0.5">{version.crack_count}</div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Max Width</div>
              <div className="text-lg font-semibold mt-0.5">
                {formatMeasurement(version.max_width_mm, version.max_width_px)}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Avg Width</div>
              <div className="text-lg font-semibold mt-0.5">
                {formatMeasurement(version.avg_width_mm, version.avg_width_px)}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Total Length</div>
              <div className="text-lg font-semibold mt-0.5">
                {formatMeasurement(version.total_length_mm, version.total_length_px)}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Total Area</div>
              <div className="text-lg font-semibold mt-0.5">
                {formatMeasurement(version.total_area_mm2, version.total_area_px, true)}
              </div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Crack Coverage</div>
              <div className="text-lg font-semibold mt-0.5">{version.crack_coverage_pct.toFixed(2)}%</div>
            </div>
            <div className="eng-card p-3">
              <div className="text-[11px] text-[#64748B]">Calibration</div>
              <div className="text-xs font-semibold mt-1 capitalize">
                {version.is_calibrated ? (version.calibration_mode === "automatic_qr" ? "Automatic marker" : version.calibration_mode?.replace(/_/g, " ")) : "Uncalibrated"}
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
          {saving && <p role="status">Saving mask and recalculating measurements…</p>}
          {historical && <p role="status">Historical version · Select the current version to edit its mask.</p>}
          <MaskEditorCanvas
            key={version.id}
            readOnly={historical || reanalysing}
            sourceUrl={`${visualizations.source}${cacheBust}`}
            maskUrl={`${visualizations.mask}${cacheBust}`}
            skeletonUrl={`${visualizations.skeleton_mask}${cacheBust}`}
            widthHeatmapUrl={`${visualizations.width_heatmap}${cacheBust}`}
            branchVisUrl={`${visualizations.branch_vis}${cacheBust}`}
            bboxVisUrl={`${visualizations.bbox_vis}${cacheBust}`}
            hairlineUrl={visualizations.hairline ? visualizations.hairline + cacheBust : undefined}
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
                <a href={`/api/inspections/${inspection.id}/export/csv?version_id=${version.id}`} className="btn-secondary px-2.5 py-1 flex items-center gap-1">
                  <Download className="w-3 h-3" /> CSV
                </a>
                <a href={`/api/inspections/${inspection.id}/export/json?version_id=${version.id}`} className="btn-secondary px-2.5 py-1 flex items-center gap-1">
                  <Download className="w-3 h-3" /> JSON
                </a>
                <a href={`/api/inspections/${inspection.id}/export/dxf?version_id=${version.id}`} className="btn-secondary px-2.5 py-1 flex items-center gap-1">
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
              <table className="min-w-[800px] w-full text-left text-xs">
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
                            {formatMeasurement(c.min_width_mm, c.min_width_px)}
                          </td>
                          <td className="py-2 px-3 font-medium">
                            {formatMeasurement(c.max_width_mm, c.max_width_px)}
                          </td>
                          <td className="py-2 px-3">
                            {formatMeasurement(c.avg_width_mm, c.avg_width_px)}
                          </td>
                          <td className="py-2 px-3">
                            {formatMeasurement(c.length_mm, c.length_px)}
                          </td>
                          <td className="py-2 px-3">
                            {formatMeasurement(c.area_mm2, c.area_px, true)}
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
