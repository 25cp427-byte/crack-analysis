import { ValidationSummary } from "../components/ValidationSummary";
import React, { useEffect, useState } from "react";
import { Save, CheckCircle2, AlertTriangle } from "lucide-react";
import { api } from "../services/api";

export const SettingsPage: React.FC = () => {
  const [cfg, setCfg] = useState<Record<string, any> | null>(null);
  const [rules, setRules] = useState<Record<string, any> | null>(null);
  const [models, setModels] = useState<any>(null);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getSettings(), api.modelsStatus()])
      .then(([sRes, mRes]) => {
        setCfg(sRes.settings);
        setRules(sRes.priority_rules);
        setModels(mRes);
      })
      .catch((e) => setErrorMsg(e.message));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cfg || !rules) return;
    setSaving(true);
    setSavedMsg(null);
    setErrorMsg(null);
    try {
      const updated = await api.updateSettings({ settings: cfg, priority_rules: rules });
      setCfg(updated.settings);
      setRules(updated.priority_rules);
      setSavedMsg("Settings and inspection classification rules saved persistently.");
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (errorMsg && (!cfg || !rules)) return <p role="alert">{errorMsg}</p>;
  if (!cfg || !rules) return <div className="text-sm text-[#64748B] py-10">Loading settings...</div>;

  return (
    <form onSubmit={handleSave} className="space-y-4 max-w-4xl mx-auto">
      {savedMsg && (
        <div className="p-3 rounded border border-[#BBD9C6] bg-[#EAF4EE] text-[#36754B] text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" /> <span>{savedMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="p-3 rounded border border-[#E8B7B7] bg-[#FBECEC] text-[#B83A3A] text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4" /> <span>{errorMsg}</span>
        </div>
      )}

      {/* AI Model & Hardware Status */}
      <div className="eng-card p-4 space-y-3">
        <h2 className="text-sm font-semibold">AI Model Readiness & Compute Hardware</h2>
        <div className="text-xs text-[#64748B]">
          CUDA Acceleration:{" "}
          <b>{models?.cuda_available ? `Available (${models.gpu?.name}, ${models.gpu?.total_vram_mb} MB VRAM)` : "Unavailable (CPU Fallback active)"}</b>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {models?.models &&
            Object.values(models.models).map((m: any) => (
              <div key={m.model_id} className="p-3 rounded border border-[#DCE1E7] bg-[#F5F6F8] space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{m.display_name}</span>
                  <span className={`font-semibold ${m.available ? "text-[#36754B]" : "text-[#B7812D]"}`}>
                    {m.available ? `Ready (${m.weights_size_mb} MB)` : "Weights Missing"}
                  </span>
                </div>
                <ValidationSummary model={m} />
                <div className="text-[11px] text-[#64748B]">{m.notes}</div>
              </div>
            ))}
        </div>
      </div>

      {/* Inference & Calibration Settings */}
      <div className="eng-card p-5 space-y-4">
        <h2 className="text-sm font-semibold">Inference, Calibration & Reporting Defaults</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Default AI Model</label>
            <select
              className="eng-input"
              value={cfg.default_model}
              onChange={(e) => setCfg({ ...cfg, default_model: e.target.value })}
            >
              {Object.entries(models?.models ?? {}).map(([id, info]: [string, any]) => (
                <option key={id} value={id} disabled={!info.available}>
                  {info.display_name || id}{info.available ? "" : " (Unavailable)"}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Compute Mode</label>
            <select
              className="eng-input"
              value={cfg.device_mode}
              onChange={(e) => setCfg({ ...cfg, device_mode: e.target.value })}
            >
              <option value="auto">Auto (Prefer CUDA GPU)</option>
              <option value="cuda">Force CUDA GPU</option>
              <option value="cpu">Force CPU</option>
            </select>
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Default Analysis Mode</label>
            <select
              className="eng-input"
              value={cfg.analysis_mode}
              onChange={(e) => setCfg({ ...cfg, analysis_mode: e.target.value })}
            >
              <option value="standard">Standard</option>
              <option value="high_detail">High-Detail Tiled</option>
            </select>
          </div>

          <div>
            <label className="block font-medium text-[#64748B] mb-1">Confidence Threshold (0.05 – 0.95)</label>
            <input
              type="number"
              step="0.05"
              min="0.05"
              max="0.95"
              className="eng-input"
              value={cfg.confidence_threshold}
              onChange={(e) => setCfg({ ...cfg, confidence_threshold: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Segmentation Threshold (0.05 – 0.95)</label>
            <input
              type="number"
              step="0.05"
              min="0.05"
              max="0.95"
              className="eng-input"
              value={cfg.segmentation_threshold}
              onChange={(e) => setCfg({ ...cfg, segmentation_threshold: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Patch Size (px)</label>
            <input
              type="number"
              step="64"
              min="256"
              max="1024"
              className="eng-input"
              value={cfg.patch_size}
              onChange={(e) => setCfg({ ...cfg, patch_size: Number(e.target.value) })}
            />
          </div>

          <div>
            <label className="block font-medium text-[#64748B] mb-1">Patch Overlap (0.0 – 0.6)</label>
            <input
              type="number"
              step="0.05"
              min="0"
              max="0.6"
              className="eng-input"
              value={cfg.patch_overlap}
              onChange={(e) => setCfg({ ...cfg, patch_overlap: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Default Reference Size (mm)</label>
            <input
              type="number"
              step="1"
              min="1"
              className="eng-input"
              value={cfg.default_reference_size_mm}
              onChange={(e) => setCfg({ ...cfg, default_reference_size_mm: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Measurement Precision (Decimals)</label>
            <input
              type="number"
              min="1"
              max="4"
              className="eng-input"
              value={cfg.measurement_precision}
              onChange={(e) => setCfg({ ...cfg, measurement_precision: Number(e.target.value) })}
            />
          </div>

          <div>
            <label className="block font-medium text-[#64748B] mb-1">Report Organization Name</label>
            <textarea
              rows={1}
              className="eng-input [field-sizing:content] resize-y"
              value={cfg.report_organization}
              onChange={(e) => setCfg({ ...cfg, report_organization: e.target.value.replace(/[\r\n]+/g, " ") })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Default Inspector Name</label>
            <input
              className="eng-input"
              value={cfg.default_inspector_name}
              onChange={(e) => setCfg({ ...cfg, default_inspector_name: e.target.value })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Image Retention (Days)</label>
            <input
              type="number"
              min="1"
              max="3650"
              className="eng-input"
              value={cfg.image_retention_days}
              onChange={(e) => setCfg({ ...cfg, image_retention_days: Number(e.target.value) })}
            />
          </div>
        </div>
      </div>

      {/* Configurable Screening Classification Rules */}
      <div className="eng-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">Configurable Inspection Priority Screening Rules</h2>
        <p className="text-xs text-[#B7812D] bg-[#FBF4E8] border border-[#E8D0A7] p-2.5 rounded">
          {rules.disclaimer}
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Low Max Width (mm)</label>
            <input
              type="number"
              step="0.05"
              min="0.05"
              className="eng-input"
              value={rules.low_max_width_mm}
              onChange={(e) => setRules({ ...rules, low_max_width_mm: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">High Min Width (mm)</label>
            <input
              type="number"
              step="0.1"
              min="0.1"
              className="eng-input"
              value={rules.high_min_width_mm}
              onChange={(e) => setRules({ ...rules, high_min_width_mm: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block font-medium text-[#64748B] mb-1">Moderate Max Length (mm)</label>
            <input
              type="number"
              step="10"
              min="10"
              className="eng-input"
              value={rules.moderate_max_length_mm}
              onChange={(e) => setRules({ ...rules, moderate_max_length_mm: Number(e.target.value) })}
            />
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button type="submit" disabled={saving} className="btn-primary px-5 py-2 text-sm flex items-center gap-2">
          <Save className="w-4 h-4" />
          <span>{saving ? "Saving..." : "Save Configuration"}</span>
        </button>
      </div>
    </form>
  );
};
