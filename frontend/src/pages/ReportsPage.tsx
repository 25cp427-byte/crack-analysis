import React, { useEffect, useState } from "react";
import { FileText, Download, QrCode } from "lucide-react";
import { api } from "../services/api";
import { InspectionSummary } from "../types";
import { PriorityBadge } from "../components/PriorityBadge";

export const ReportsPage: React.FC = () => {
  const [error, setError] = useState("");
  const [items, setItems] = useState<InspectionSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .completedInspections()
      .then(setItems)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-4">
      <div className="eng-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold">Engineering Reports & Calibration Sheets</h2>
          <p className="text-xs text-[#64748B]">
            Download A4 PDF inspection reports generated directly from persisted analysis versions, or export CSV/JSON/DXF.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href="/api/calibration/printable-marker?size_mm=50&marker_type=aruco&format=pdf"
            download="CrackSHM_ArUco_DICT4X4_50mm.pdf"
            className="btn-primary px-3.5 py-2 text-xs flex items-center gap-1.5"
          >
            <QrCode className="w-4 h-4" /> 50 mm ArUco Sheet (PDF)
          </a>
          <a
            href="/api/calibration/printable-marker?size_mm=20&marker_type=aruco&format=pdf"
            download="CrackSHM_ArUco_DICT4X4_20mm.pdf"
            className="btn-secondary px-3.5 py-2 text-xs flex items-center gap-1.5"
          >
            <QrCode className="w-4 h-4" /> 20 mm Close-Up Sheet (PDF)
          </a>
        </div>
      </div>

      <div className="eng-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-[720px] w-full text-left text-xs">
            <thead className="bg-[#F5F6F8] text-[#64748B] border-b border-[#DCE1E7]">
              <tr>
                <th className="py-2.5 px-3">Inspection ID</th>
                <th className="py-2.5 px-3">Structure / Member</th>
                <th className="py-2.5 px-3">Inspector</th>
                <th className="py-2.5 px-3">Version</th>
                <th className="py-2.5 px-3">Priority</th>
                <th className="py-2.5 px-3 text-right">Exports</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE1E7]">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-[#64748B]">
                    Loading completed inspections...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-[#64748B]">
                    {error ? <span role="alert">{error}</span> : "No analysed inspections ready for reporting yet."}
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-3 font-medium">{item.id}</td>
                    <td className="py-2.5 px-3">
                      {item.building_name} — <b>{item.member_code}</b>
                    </td>
                    <td className="py-2.5 px-3">{item.inspector_name}</td>
                    <td className="py-2.5 px-3">
                      v{item.current_version?.version_number}{" "}
                      {item.current_version?.is_manually_corrected ? "(Edited)" : "(AI)"}
                    </td>
                    <td className="py-2.5 px-3">
                      <PriorityBadge priority={item.priority} />
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <div className="inline-flex flex-wrap gap-1.5 justify-end">
                        <a
                          href={`/api/inspections/${item.id}/report/pdf`}
                          className="btn-primary px-2.5 py-1 flex items-center gap-1"
                        >
                          <FileText className="w-3 h-3" /> PDF
                        </a>
                        <a
                          href={`/api/inspections/${item.id}/export/csv`}
                          className="btn-secondary px-2 py-1 flex items-center gap-1"
                        >
                          <Download className="w-3 h-3" /> CSV
                        </a>
                        <a
                          href={`/api/inspections/${item.id}/export/json`}
                          className="btn-secondary px-2 py-1"
                        >
                          JSON
                        </a>
                        <a
                          href={`/api/inspections/${item.id}/export/dxf`}
                          className="btn-secondary px-2 py-1"
                        >
                          DXF
                        </a>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
