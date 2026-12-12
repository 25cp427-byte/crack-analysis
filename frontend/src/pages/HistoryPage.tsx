import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Search, Trash2, Copy, Edit3, ExternalLink, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import { InspectionSummary } from "../types";
import { PriorityBadge } from "../components/PriorityBadge";

export const HistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [items, setItems] = useState<InspectionSummary[]>([]);
  const [error, setError] = useState("");
  const [page, setPage] = useState(1);
  const requestId = React.useRef(0);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [priority, setPriority] = useState("");
  const [calStatus, setCalStatus] = useState("");
  const [editing, setEditing] = useState<InspectionSummary | null>(null);
  const [editNotes, setEditNotes] = useState("");
  const [editLocation, setEditLocation] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  const fetchList = useCallback(async () => {
    const seq = ++requestId.current;
    setError("");
    setLoading(true);
    try {
      const res = await api.listInspections({
        search: search || undefined,
        priority: priority || undefined,
        calibration_status: calStatus || undefined,
        page, page_size: 50,
      });
      if (seq !== requestId.current) return;
      if (page > 1 && !res.items.length) setPage(page - 1);
      setItems(res.items);
      setTotal(res.total);
    } catch (e: any) {
      if (seq === requestId.current) setError(e.message);
    } finally {
      if (seq === requestId.current) setLoading(false);
    }
  }, [search, priority, calStatus, page]);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  const handleDuplicate = async (id: string) => {
    await api.duplicateInspection(id);
    fetchList();
  };

  const handleDelete = async (id: string) => {
    await api.deleteInspection(id);
    setConfirmDelete(null);
    fetchList();
  };

  const handleSaveEdit = async () => {
    if (!editing) return;
    await api.updateInspection(editing.id, {
      inspection_location: editLocation,
      notes: editNotes,
    });
    setEditing(null);
    fetchList();
  };

  return (
    <div className="space-y-4">
      {error && <div role="alert" className="text-red-800">{error}</div>}
      {/* Filters */}
      <div className="eng-card p-4 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-[#64748B] mb-1">
            Search (ID, Structure, Member, Inspector)
          </label>
          <div className="relative">
            <Search className="w-4 h-4 text-[#64748B] absolute left-2.5 top-2.5" />
            <input
              className="eng-input pl-8"
              placeholder="Filter inspections..."
              value={search}
              onChange={(e) => { setPage(1); setSearch(e.target.value); }}
            />
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium text-[#64748B] mb-1">Priority</label>
          <select className="eng-input" value={priority} onChange={(e) => { setPage(1); setPriority(e.target.value); }}>
            <option value="">All Priorities</option>
            <option value="Low">Low</option>
            <option value="Moderate">Moderate</option>
            <option value="High">High</option>
            <option value="Review required">Review required</option>
            <option value="Unclassified">Unclassified</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-[#64748B] mb-1">Calibration Status</label>
          <select className="eng-input" value={calStatus} onChange={(e) => { setPage(1); setCalStatus(e.target.value); }}>
            <option value="">All Statuses</option>
            <option value="calibrated">Calibrated</option>
            <option value="uncalibrated">Uncalibrated</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="eng-card overflow-hidden">
        <div className="px-4 py-3 border-b border-[#DCE1E7] flex items-center justify-between">
          <h2 className="text-sm font-semibold">Saved Inspections ({total})</h2>
          {total > 50 && <div className="flex gap-2 text-xs items-center">
            <button type="button" className="btn-secondary p-2" disabled={page <= 1 || loading} onClick={() => setPage(page - 1)}>Previous</button>
            <span>Page {page} of {Math.ceil(total / 50)}</span>
            <button type="button" className="btn-secondary p-2" disabled={page * 50 >= total || loading} onClick={() => setPage(page + 1)}>Next</button>
          </div>}
          <button type="button" onClick={fetchList} className="btn-secondary px-2.5 py-1 text-xs flex items-center gap-1">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-[900px] w-full text-left text-xs">
            <thead className="bg-[#F5F6F8] text-[#64748B] border-b border-[#DCE1E7]">
              <tr>
                <th className="py-2.5 px-3">Inspection ID</th>
                <th className="py-2.5 px-3">Date</th>
                <th className="py-2.5 px-3">Structure / Building</th>
                <th className="py-2.5 px-3">Member ID</th>
                <th className="py-2.5 px-3">Inspector</th>
                <th className="py-2.5 px-3">Calibration</th>
                <th className="py-2.5 px-3">Cracks / Max W</th>
                <th className="py-2.5 px-3">Priority</th>
                <th className="py-2.5 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE1E7]">
              {loading ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-[#64748B]">
                    Loading inspection records...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-[#64748B]">
                    No matching inspections found.
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-3 font-medium">
                      <Link to={`/inspections/${item.id}/results`} className="text-[#315D78] hover:underline">
                        {item.id}
                      </Link>
                    </td>
                    <td className="py-2.5 px-3 text-[#64748B]">
                      {item.inspection_datetime ? item.inspection_datetime.slice(0, 10) : "—"}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="font-medium">{item.building_name}</div>
                      <div className="text-[11px] text-[#64748B]">{item.inspection_location}</div>
                    </td>
                    <td className="py-2.5 px-3">
                      <b>{item.member_code}</b>
                      <div className="text-[11px] text-[#64748B]">{item.member_type}</div>
                    </td>
                    <td className="py-2.5 px-3">{item.inspector_name}</td>
                    <td className="py-2.5 px-3 capitalize">{item.calibration_status}</td>
                    <td className="py-2.5 px-3">
                      {item.current_version
                        ? `${item.current_version.crack_count} cracks • ${
                            item.current_version.max_width_mm !== null
                              ? `${item.current_version.max_width_mm} mm`
                              : `${item.current_version.max_width_px ?? "—"} px`
                          }`
                        : item.status}
                    </td>
                    <td className="py-2.5 px-3">
                      <PriorityBadge priority={item.priority} />
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => navigate(`/inspections/${item.id}/results`)}
                          title="Open Results"
                          className="btn-secondary p-1.5"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditing(item);
                            setEditLocation(item.inspection_location);
                            setEditNotes(item.notes || "");
                          }}
                          title="Edit Metadata"
                          className="btn-secondary p-1.5"
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDuplicate(item.id).catch(e => setError(e.message))}
                          title="Duplicate Inspection Metadata"
                          className="btn-secondary p-1.5"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDelete(item.id)}
                          title="Delete Inspection"
                          className="btn-secondary p-1.5 text-[#B83A3A]"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Edit Metadata Modal */}
      {editing && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <div className="eng-card p-5 max-w-md w-full space-y-3">
            <h3 className="text-sm font-semibold">Edit Metadata — {editing.id}</h3>
            <div>
              <label className="block text-xs text-[#64748B] mb-1">Inspection Location</label>
              <input className="eng-input" value={editLocation} onChange={(e) => setEditLocation(e.target.value)} />
            </div>
            <div>
              <label className="block text-xs text-[#64748B] mb-1">Notes</label>
              <textarea rows={3} className="eng-input" value={editNotes} onChange={(e) => setEditNotes(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditing(null)} className="btn-secondary px-3 py-1.5 text-xs">
                Cancel
              </button>
              <button type="button" onClick={() => handleSaveEdit().catch(e => setError(e.message))} className="btn-primary px-4 py-1.5 text-xs">
                Save Changes
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {confirmDelete && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <div className="eng-card p-5 max-w-sm w-full space-y-3">
            <h3 className="text-sm font-semibold text-[#B83A3A]">Confirm Inspection Deletion</h3>
            <p className="text-xs text-[#64748B]">
              Delete inspection <b>{confirmDelete}</b> and its associated measurements? This action cannot be undone.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setConfirmDelete(null)} className="btn-secondary px-3 py-1.5 text-xs">
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleDelete(confirmDelete).catch(e => setError(e.message))}
                className="px-4 py-1.5 text-xs rounded bg-[#B83A3A] text-white font-medium"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
