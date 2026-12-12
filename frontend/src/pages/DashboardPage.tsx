import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Camera,
  Upload,
  PlusSquare,
  History,
  FileText,
  AlertTriangle,
  Activity,
  Layers,
  Ruler,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  CartesianGrid,
  Legend,
} from "recharts";
import { api } from "../services/api";
import { DashboardStats } from "../types";
import { PriorityBadge } from "../components/PriorityBadge";

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    api
      .dashboardStats()
      .then(setStats)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="text-sm text-[#64748B] py-10">Loading inspection dashboard...</div>;
  }

  if (error) {
    return (
      <div className="eng-card p-5 border-[#E8B7B7] bg-[#FBECEC] text-[#B83A3A] text-sm">
        Failed to load dashboard statistics: {error}
      </div>
    );
  }

  if (!stats) return null;

  const isEmpty = stats.total_inspections === 0;

  return (
    <div className="space-y-5">
      {/* Quick Actions */}
      <div className="eng-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-[#1F2937]">Inspection Operations</h2>
          <p className="text-xs text-[#64748B]">
            Real-time metrics computed directly from persisted structural inspection records.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => navigate("/inspections/new?source=camera")}
            className="btn-primary px-3.5 py-2 text-xs flex items-center gap-1.5"
          >
            <Camera className="w-3.5 h-3.5" /> Capture Photo
          </button>
          <button
            type="button"
            onClick={() => navigate("/inspections/new?source=upload")}
            className="btn-secondary px-3.5 py-2 text-xs flex items-center gap-1.5"
          >
            <Upload className="w-3.5 h-3.5" /> Upload Image
          </button>
          <Link to="/inspections/new" className="btn-secondary px-3.5 py-2 text-xs flex items-center gap-1.5">
            <PlusSquare className="w-3.5 h-3.5" /> New Inspection
          </Link>
          <Link to="/history" className="btn-secondary px-3.5 py-2 text-xs flex items-center gap-1.5">
            <History className="w-3.5 h-3.5" /> View History
          </Link>
          <Link to="/reports" className="btn-secondary px-3.5 py-2 text-xs flex items-center gap-1.5">
            <FileText className="w-3.5 h-3.5" /> Generate Report
          </Link>
        </div>
      </div>

      {/* KPI Summary Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-3">
        <div className="eng-card p-3.5">
          <div className="text-xs text-[#64748B] flex items-center justify-between">
            <span>Total Inspections</span>
            <Activity className="w-4 h-4 text-[#315D78]" />
          </div>
          <div className="text-2xl font-semibold mt-1">{stats.total_inspections}</div>
          <div className="text-[11px] text-[#64748B] mt-0.5">{stats.pending_count} pending</div>
        </div>

        <div className="eng-card p-3.5">
          <div className="text-xs text-[#64748B] flex items-center justify-between">
            <span>Detected Cracks</span>
            <Layers className="w-4 h-4 text-[#315D78]" />
          </div>
          <div className="text-2xl font-semibold mt-1">{stats.total_crack_components}</div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Connected components</div>
        </div>

        <div className="eng-card p-3.5">
          <div className="text-xs text-[#64748B]">Priority Breakdown</div>
          <div className="flex items-center gap-3 mt-2 text-xs">
            <span className="font-semibold text-[#36754B]">L: {stats.low_priority_count}</span>
            <span className="font-semibold text-[#B7812D]">M: {stats.moderate_priority_count}</span>
            <span className="font-semibold text-[#B83A3A]">H: {stats.high_priority_count}</span>
          </div>
          <div className="text-[11px] text-[#64748B] mt-1">Screening categories</div>
        </div>

        <div className="eng-card p-3.5">
          <div className="text-xs text-[#64748B] flex items-center justify-between">
            <span>Requires Review</span>
            <AlertTriangle className="w-4 h-4 text-[#B7812D]" />
          </div>
          <div className="text-2xl font-semibold mt-1 text-[#B7812D]">{stats.requires_review_count}</div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Uncalibrated / quality / severe</div>
        </div>

        <div className="eng-card p-3.5 col-span-2 sm:col-span-1">
          <div className="text-xs text-[#64748B] flex items-center justify-between">
            <span>Avg Calibrated Width</span>
            <Ruler className="w-4 h-4 text-[#315D78]" />
          </div>
          <div className="text-2xl font-semibold mt-1">
            {stats.avg_calibrated_width_mm !== null ? `${stats.avg_calibrated_width_mm} mm` : "N/A"}
          </div>
          <div className="text-[11px] text-[#64748B] mt-0.5">
            Across {stats.calibrated_record_count} calibrated records
          </div>
        </div>
      </div>

      {isEmpty ? (
        <div className="eng-card p-10 text-center space-y-3">
          <h3 className="text-base font-semibold text-[#1F2937]">No Structural Inspections Recorded Yet</h3>
          <p className="text-sm text-[#64748B] max-w-lg mx-auto">
            Start a new inspection to capture or upload concrete surface imagery, perform 50 mm QR or manual
            calibration, and run local AI crack segmentation.
          </p>
          <div className="pt-2">
            <Link to="/inspections/new" className="btn-primary px-4 py-2 text-sm inline-flex items-center gap-2">
              <PlusSquare className="w-4 h-4" /> Create First Inspection
            </Link>
          </div>
        </div>
      ) : (
        <>
          {/* Most Recent Inspection Banner */}
          {stats.most_recent_inspection && (
            <div className="eng-card p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-0.5">
                <div className="text-xs uppercase tracking-wider text-[#64748B] font-semibold">
                  Most Recent Inspection
                </div>
                <div className="text-sm font-semibold">
                  {stats.most_recent_inspection.id} — {stats.most_recent_inspection.building_name} (
                  {stats.most_recent_inspection.member_code})
                </div>
                <div className="text-xs text-[#64748B]">
                  Inspector: {stats.most_recent_inspection.inspector_name} • Calibration:{" "}
                  {stats.most_recent_inspection.calibration_status}
                </div>
              </div>
              <div className="flex items-center gap-3">
                <PriorityBadge priority={stats.most_recent_inspection.priority} />
                <Link
                  to={`/inspections/${stats.most_recent_inspection.id}/results`}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  Open Results
                </Link>
              </div>
            </div>
          )}

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="eng-card p-4">
              <h3 className="text-sm font-semibold mb-3">Inspections Over Time</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats.charts.inspections_over_time}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#315D78" name="Inspections" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="eng-card p-4">
              <h3 className="text-sm font-semibold mb-3">Inspection Priority Distribution</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={stats.charts.priority_distribution.filter((d) => d.value > 0)}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={78}
                      label
                    >
                      {stats.charts.priority_distribution
                        .filter((d) => d.value > 0)
                        .map((entry, idx) => (
                          <Cell key={idx} fill={entry.color} />
                        ))}
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="eng-card p-4">
              <h3 className="text-sm font-semibold mb-3">Calibrated Crack Width Trends (mm)</h3>
              {stats.charts.width_trends.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-[#64748B]">
                  No calibrated crack width measurements yet.
                </div>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={stats.charts.width_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Line type="monotone" dataKey="max_width_mm" stroke="#B83A3A" name="Max Width (mm)" strokeWidth={2} />
                      <Line type="monotone" dataKey="avg_width_mm" stroke="#315D78" name="Avg Width (mm)" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="eng-card p-4">
              <h3 className="text-sm font-semibold mb-3">Calibrated Crack Length Trends (mm)</h3>
              {stats.charts.length_trends.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-[#64748B]">
                  No calibrated crack length measurements yet.
                </div>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={stats.charts.length_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Line type="monotone" dataKey="total_length_mm" stroke="#36754B" name="Total Length (mm)" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Recent Inspections Table */}
          <div className="eng-card overflow-hidden">
            <div className="px-4 py-3 border-b border-[#DCE1E7] flex items-center justify-between">
              <h3 className="text-sm font-semibold">Recent Inspection History</h3>
              <Link to="/history" className="text-xs text-[#315D78] hover:underline">
                View all →
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-[760px] w-full text-left text-xs">
                <thead className="bg-[#F5F6F8] text-[#64748B] border-b border-[#DCE1E7]">
                  <tr>
                    <th className="py-2.5 px-3">Inspection ID</th>
                    <th className="py-2.5 px-3">Structure / Building</th>
                    <th className="py-2.5 px-3">Member</th>
                    <th className="py-2.5 px-3">Inspector</th>
                    <th className="py-2.5 px-3">Calibration</th>
                    <th className="py-2.5 px-3">Max Width</th>
                    <th className="py-2.5 px-3">Priority</th>
                    <th className="py-2.5 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DCE1E7]">
                  {stats.recent_inspections.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50">
                      <td className="py-2.5 px-3 font-medium">{item.id}</td>
                      <td className="py-2.5 px-3">{item.building_name}</td>
                      <td className="py-2.5 px-3">
                        {item.member_code} <span className="text-[#64748B]">({item.member_type})</span>
                      </td>
                      <td className="py-2.5 px-3">{item.inspector_name}</td>
                      <td className="py-2.5 px-3 capitalize">{item.calibration_status}</td>
                      <td className="py-2.5 px-3">
                        {item.current_version?.max_width_mm !== null &&
                        item.current_version?.max_width_mm !== undefined
                          ? `${item.current_version.max_width_mm} mm`
                          : item.current_version?.max_width_px
                          ? `${item.current_version.max_width_px} px`
                          : "—"}
                      </td>
                      <td className="py-2.5 px-3">
                        <PriorityBadge priority={item.priority} />
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <Link
                          to={`/inspections/${item.id}/results`}
                          className="text-[#315D78] font-medium hover:underline"
                        >
                          Open
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
