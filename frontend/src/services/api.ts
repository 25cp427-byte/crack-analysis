import {
  AnalysisResultsResponse,
  DashboardStats,
  InspectionSummary,
} from "../types";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      msg = Array.isArray(data.detail)
        ? data.detail.map((issue: any) => [issue.loc?.slice(1).join("."), issue.msg].filter(Boolean).join(" — ")).join("; ")
        : data.detail || data.message || msg;
    } catch {
      // ignore non-json error
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; database: string }>("/api/health"),
  modelsStatus: () => request<{ cuda_available: boolean; gpu: { name: string; total_vram_mb: number } | null; models: Record<string, any> }>("/api/models/status"),
  dashboardStats: () => request<DashboardStats>("/api/dashboard/statistics"),
  references: () => request<{ repositories: any[]; module_mapping: any[] }>("/api/references"),
  getSettings: () => request<{ settings: Record<string, any>; priority_rules: Record<string, any> }>("/api/settings"),
  updateSettings: (payload: { settings: Record<string, any>; priority_rules?: Record<string, any> }) =>
    request<{ settings: Record<string, any>; priority_rules: Record<string, any> }>("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  createInspection: (payload: Record<string, any>) =>
    request<InspectionSummary>("/api/inspections", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listInspections: (params: Record<string, string | number | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return request<{ total: number; page: number; page_size: number; items: InspectionSummary[] }>(
      `/api/inspections?${qs.toString()}`
    );
  },

  completedInspections: async () => {
    const items: InspectionSummary[] = [];
    for (let page = 1; ; page++) {
      const result = await api.listInspections({ analyzed_only: 1, page, page_size: 100 });
      items.push(...result.items);
      if (items.length >= result.total || !result.items.length) return items;
    }
  },

  getInspection: (id: string) => request<InspectionSummary>(`/api/inspections/${id}`),
  updateInspection: (id: string, payload: Record<string, any>) =>
    request<InspectionSummary>(`/api/inspections/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  duplicateInspection: (id: string) =>
    request<InspectionSummary>(`/api/inspections/${id}/duplicate`, { method: "POST" }),
  deleteInspection: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/api/inspections/${id}`, { method: "DELETE" }),

  uploadImage: async (inspectionId: string, file: File) => {
    const fd = new FormData();
    fd.append("inspection_id", inspectionId);
    fd.append("file", file);
    return request<any>("/api/images/upload", { method: "POST", body: fd });
  },

  checkQuality: async (inspectionId: string) => {
    const fd = new FormData();
    fd.append("inspection_id", inspectionId);
    return request<any>("/api/images/quality-check", { method: "POST", body: fd });
  },

  calibrateAutomatic: (payload: { inspection_id: string; reference_size_mm: number; manual_corners?: number[][] }) =>
    request<any>("/api/calibration/automatic", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  calibrateManual: (payload: {
    inspection_id: string;
    mode: string;
    reference_size_mm: number;
    height_mm?: number;
    points?: number[][];
    notes?: string;
  }) =>
    request<any>("/api/calibration/manual", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  startAnalysis: (inspectionId: string, payload: Record<string, any>) =>
    request<{ job_id: string; inspection_id: string; status: string }>(
      `/api/inspections/${inspectionId}/analyse`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),

  getAnalysisStatus: (inspectionId: string) =>
    request<{
      job_id?: string;
      status: string;
      stage: string;
      progress_pct: number;
      device_used?: string;
      error_message?: string;
    }>(`/api/inspections/${inspectionId}/status`),

  getResults: (inspectionId: string, versionId?: number) =>
    request<AnalysisResultsResponse>(
      `/api/inspections/${inspectionId}/results${versionId ? `?version_id=${versionId}` : ""}`
    ),

  updateMask: (inspectionId: string, mask_png_base64: string, roi_polygon?: number[][] | null, base_version_id?: number, reference?: { points: number[][]; distance_mm: number }) =>
    request<{ status: string; version_id: number; version_number: number }>(
      `/api/inspections/${inspectionId}/mask`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mask_png_base64, roi_polygon, base_version_id, reference }),
      }
    ),

  recalculate: (inspectionId: string, roi_polygon?: number[][] | null) =>
    request<{ status: string; version_id: number; version_number: number }>(
      `/api/inspections/${inspectionId}/recalculate`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ roi_polygon }),
      }
    ),

  compareInspections: (inspection_ids: string[]) =>
    request<{ comparison: any; timeline: any[] }>("/api/inspections/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ inspection_ids }),
    }),
};
