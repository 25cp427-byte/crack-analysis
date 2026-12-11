import React, { useEffect, useState } from "react";
import { GitCompare, AlertTriangle } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { api } from "../services/api";
import { InspectionSummary } from "../types";
import { PriorityBadge } from "../components/PriorityBadge";

export const ComparePage: React.FC = () => {
  const [inspections, setInspections] = useState<InspectionSummary[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [result, setResult] = useState<{ comparison: any; timeline: any[] } | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    api
      .listInspections({ page_size: 100 })
      .then((res) => {
        setInspections(res.items.filter((i) => i.current_version !== null));
      })
      .catch((e) => setErrorMsg(e.message));
  }, []);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleCompare = async () => {
    setErrorMsg(null);
    if (selectedIds.length < 2) {
      setErrorMsg("Select at least two analysed inspections of the same structural member.");
      return;
    }
    setLoading(true);
    try {
      const res = await api.compareInspections(selectedIds);
      setResult(res);
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="eng-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold">Select Inspections to Compare ({selectedIds.length} selected)</h2>
            <p className="text-xs text-[#64748B]">
              Choose two or more inspections of the same Structural Member ID. Physical growth requires compatible
              calibration and viewpoint alignment.
            </p>
          </div>
          <button
            type="button"
            disabled={loading || selectedIds.length < 2}
            onClick={handleCompare}
            className="btn-primary px-4 py-2 text-xs flex items-center gap-1.5"
          >
            <GitCompare className="w-3.5 h-3.5" />
            <span>{loading ? "Comparing..." : "Run Comparison"}</span>
          </button>
        </div>

        {errorMsg && (
          <div className="p-3 rounded border border-[#E8B7B7] bg-[#FBECEC] text-[#B83A3A] text-xs">
            {errorMsg}
          </div>
        )}

        <div className="overflow-x-auto max-h-64 border border-[#DCE1E7] rounded">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F5F6F8] text-[#64748B] border-b border-[#DCE1E7] sticky top-0">
              <tr>
                <th className="py-2 px-3 w-8">Select</th>
                <th className="py-2 px-3">Inspection ID</th>
                <th className="py-2 px-3">Member ID</th>
                <th className="py-2 px-3">Building</th>
                <th className="py-2 px-3">Date</th>
                <th className="py-2 px-3">Calibration</th>
                <th className="py-2 px-3">Max Width</th>
                <th className="py-2 px-3">Priority</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE1E7]">
              {inspections.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-[#64748B]">
                    No analysed inspections available for comparison yet.
                  </td>
                </tr>
              ) : (
                inspections.map((i) => (
                  <tr key={i.id} className="hover:bg-slate-50">
                    <td className="py-2 px-3">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(i.id)}
                        onChange={() => toggleSelect(i.id)}
                      />
                    </td>
                    <td className="py-2 px-3 font-medium">{i.id}</td>
                    <td className="py-2 px-3 font-semibold">{i.member_code}</td>
                    <td className="py-2 px-3">{i.building_name}</td>
                    <td className="py-2 px-3">{i.inspection_datetime?.slice(0, 10) || "—"}</td>
                    <td className="py-2 px-3 capitalize">{i.calibration_status}</td>
                    <td className="py-2 px-3">
                      {i.current_version?.max_width_mm !== null && i.current_version?.max_width_mm !== undefined
                        ? `${i.current_version.max_width_mm} mm`
                        : `${i.current_version?.max_width_px ?? "—"} px`}
                    </td>
                    <td className="py-2 px-3">
                      <PriorityBadge priority={i.priority} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {result && (
        <div className="space-y-4">
          {/* Trend Summary */}
          <div className="eng-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs uppercase text-[#64748B] font-semibold">Progression Assessment</div>
                <div className="text-lg font-semibold mt-0.5">{result.comparison.trend_status}</div>
              </div>
              <div className="text-xs text-[#64748B]">
                Alignment ({result.comparison.alignment?.method}):{" "}
                <b>{result.comparison.alignment?.aligned ? "Aligned" : "Uncertain / Unaligned"}</b> (score{" "}
                {result.comparison.alignment?.score}, {result.comparison.alignment?.inliers} inliers)
              </div>
            </div>

            {result.comparison.warnings?.length > 0 && (
              <div className="p-3 rounded border border-[#E8D0A7] bg-[#FBF4E8] text-xs text-[#926116] flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <div>{result.comparison.warnings.join(" ")}</div>
              </div>
            )}

            {result.comparison.comparable && (
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
                <div className="p-3 rounded bg-[#F5F6F8] border border-[#DCE1E7]">
                  <div className="text-[#64748B]">Max Width Delta</div>
                  <div className="text-base font-semibold mt-0.5">
                    {result.comparison.deltas.max_width_delta_mm > 0 ? "+" : ""}
                    {result.comparison.deltas.max_width_delta_mm} mm
                  </div>
                </div>
                <div className="p-3 rounded bg-[#F5F6F8] border border-[#DCE1E7]">
                  <div className="text-[#64748B]">Length Delta</div>
                  <div className="text-base font-semibold mt-0.5">
                    {result.comparison.deltas.length_delta_mm > 0 ? "+" : ""}
                    {result.comparison.deltas.length_delta_mm} mm
                  </div>
                </div>
                <div className="p-3 rounded bg-[#F5F6F8] border border-[#DCE1E7]">
                  <div className="text-[#64748B]">Area Delta</div>
                  <div className="text-base font-semibold mt-0.5">
                    {result.comparison.deltas.area_delta_mm2 > 0 ? "+" : ""}
                    {result.comparison.deltas.area_delta_mm2} mm²
                  </div>
                </div>
                <div className="p-3 rounded bg-[#F5F6F8] border border-[#DCE1E7]">
                  <div className="text-[#64748B]">Coverage Delta</div>
                  <div className="text-base font-semibold mt-0.5">
                    {result.comparison.deltas.coverage_delta_pct > 0 ? "+" : ""}
                    {result.comparison.deltas.coverage_delta_pct}%
                  </div>
                </div>
                <div className="p-3 rounded bg-[#F5F6F8] border border-[#DCE1E7]">
                  <div className="text-[#64748B]">Priority Shift</div>
                  <div className="text-xs font-semibold mt-1">
                    {result.comparison.deltas.priority_from} → {result.comparison.deltas.priority_to}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Side-by-side Previous vs Latest */}
          {result.timeline.length >= 2 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[
                { label: "Baseline / Previous Inspection", item: result.timeline[0] },
                { label: "Latest Inspection", item: result.timeline[result.timeline.length - 1] },
              ].map(({ label, item }) => (
                <div key={item.inspection_id} className="eng-card p-3 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold">
                      {label}: {item.inspection_id}
                    </span>
                    <PriorityBadge priority={item.priority} />
                  </div>
                  <div className="text-[11px] text-[#64748B]">
                    Date: {item.inspection_datetime?.slice(0, 10)} • Max Width:{" "}
                    {item.max_width_mm !== null ? `${item.max_width_mm} mm` : "Uncalibrated"} • Length:{" "}
                    {item.total_length_mm !== null ? `${item.total_length_mm} mm` : "Uncalibrated"}
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <img src={item.source_url} alt="Source" className="w-full h-44 object-contain bg-slate-900 rounded" />
                    <img src={item.overlay_url} alt="Segmentation" className="w-full h-44 object-contain bg-slate-900 rounded" />
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Historical Chart */}
          <div className="eng-card p-4">
            <h3 className="text-sm font-semibold mb-3">Historical Measurement Progression</h3>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={result.timeline}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="inspection_id" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Line type="monotone" dataKey="max_width_mm" stroke="#B83A3A" name="Max Width (mm)" strokeWidth={2} />
                  <Line type="monotone" dataKey="avg_width_mm" stroke="#315D78" name="Avg Width (mm)" strokeWidth={2} />
                  <Line type="monotone" dataKey="crack_coverage_pct" stroke="#36754B" name="Coverage (%)" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
