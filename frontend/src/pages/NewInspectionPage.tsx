import { ValidationSummary } from "../components/ValidationSummary";
import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  CheckCircle2,
  AlertTriangle,
  Upload,
  QrCode,
  Ruler,
  Play,
  Download,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { api } from "../services/api";
import { CameraCapture } from "../components/CameraCapture";
import { CalibrationCanvas } from "../components/CalibrationCanvas";
import { QualityReport } from "../types";

const MEMBER_TYPES = [
  "Concrete Wall",
  "Beam",
  "Column",
  "Slab",
  "Bridge Deck / Girder",
  "Foundation",
  "Building Facade",
  "Concrete Road / Pavement",
  "Other Concrete Surface",
];

export const NewInspectionPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [step, setStep] = useState(1);
  const [showOptional, setShowOptional] = useState(false);

  // Step 1: Metadata
  const [projectName, setProjectName] = useState("Structural Health Survey");
  const [buildingName, setBuildingName] = useState("");
  const [location, setLocation] = useState("");
  const [memberCode, setMemberCode] = useState("");
  const [memberType, setMemberType] = useState("Concrete Wall");
  const [inspectorName, setInspectorName] = useState("Structural Inspector");
  const [inspectionDatetime, setInspectionDatetime] = useState(
    new Date().toISOString().slice(0, 16)
  );
  const [materialType, setMaterialType] = useState("Reinforced Concrete");
  const [surfaceCondition, setSurfaceCondition] = useState("Dry / Exposed");
  const [environmentalNotes, setEnvironmentalNotes] = useState("");
  const [notes, setNotes] = useState("");

  const [inspectionId, setInspectionId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  // Step 2: Image upload & capture
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [uploadedInfo, setUploadedInfo] = useState<{
    original_filename: string;
    width_px: number;
    height_px: number;
    file_size_bytes: number;
    original_url: string;
    thumbnail_url: string;
    uploaded_at: number;
    quality: QualityReport;
  } | null>(null);

  // Step 3: Calibration
  const [calMode, setCalMode] = useState<"automatic_qr" | "manual_two_point" | "manual_four_point" | "uncalibrated">("automatic_qr");
  const [referenceSizeMm, setReferenceSizeMm] = useState(50);
  const [rectHeightMm, setRectHeightMm] = useState(50);
  const [calPoints, setCalPoints] = useState<number[][]>([]);
  const [calResult, setCalResult] = useState<any>(null);
  const [calibrating, setCalibrating] = useState(false);

  // Step 4: AI Analysis
  const [modelsStatus, setModelsStatus] = useState<any>(null);
  const [selectedModel, setSelectedModel] = useState("segformer_b0");
  const [analysisMode, setAnalysisMode] = useState<"standard" | "high_detail" | "hairline">("standard");
  const [deviceMode, setDeviceMode] = useState<"auto" | "cuda" | "cpu">("auto");
  const [patchSize, setPatchSize] = useState(512);
  const [patchOverlap, setPatchOverlap] = useState(0.25);
  const [jobState, setJobState] = useState<{
    status: string;
    stage: string;
    progress_pct: number;
    error_message?: string;
  } | null>(null);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    api.modelsStatus().then(setModelsStatus).catch(() => undefined);
    api
      .getSettings()
      .then((res) => {
        if (res.settings?.default_inspector_name) setInspectorName(res.settings.default_inspector_name);
        if (res.settings?.default_reference_size_mm) setReferenceSizeMm(res.settings.default_reference_size_mm);
        if (res.settings?.default_model) setSelectedModel(res.settings.default_model);
        if (res.settings?.analysis_mode) setAnalysisMode(res.settings.analysis_mode);
        if (res.settings?.device_mode) setDeviceMode(res.settings.device_mode);
        if (res.settings?.patch_size) setPatchSize(res.settings.patch_size);
        if (res.settings?.patch_overlap !== undefined) setPatchOverlap(res.settings.patch_overlap);
      })
      .catch(() => undefined);
  }, []);

  const handleCreateInspection = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!buildingName.trim() || !location.trim() || !memberCode.trim()) {
      setErrorMsg("Building/Structure Name, Location, and Structural Member ID are required.");
      return;
    }
    setCreating(true);
    try {
      const created = await api.createInspection({
        project_name: projectName,
        building_name: buildingName,
        inspection_location: location,
        member_code: memberCode,
        member_type: memberType,
        inspector_name: inspectorName,
        inspection_datetime: new Date(inspectionDatetime).toISOString(),
        material_type: materialType,
        surface_condition: surfaceCondition,
        environmental_notes: environmentalNotes || null,
        notes: notes || null,
      });
      setInspectionId(created.id);
      setStep(2);
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setCreating(false);
    }
  };

  const handleFileUpload = async (file: File) => {
    if (!inspectionId) return;
    setErrorMsg(null);
    setUploading(true);
    try {
      const res = await api.uploadImage(inspectionId, file);
      setUploadedInfo({ ...res, uploaded_at: Date.now() });
      setCalResult(null);
      setCalPoints([]);
      if (res.quality?.marker_visible) {
        setCalMode("automatic_qr");
      } else {
        setCalMode("manual_two_point");
      }
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleRunCalibration = async () => {
    if (!inspectionId) return;
    setErrorMsg(null);
    setCalibrating(true);
    try {
      if (calMode === "automatic_qr") {
        const res = await api.calibrateAutomatic({
          inspection_id: inspectionId,
          reference_size_mm: referenceSizeMm,
        });
        setCalResult(res);
      } else if (calMode === "manual_two_point") {
        if (calPoints.length !== 2) {
          throw new Error("Select 2 points on the image for manual scale calibration.");
        }
        const res = await api.calibrateManual({
          inspection_id: inspectionId,
          mode: "manual_two_point",
          reference_size_mm: referenceSizeMm,
          points: calPoints,
        });
        setCalResult(res);
      } else if (calMode === "manual_four_point") {
        if (calPoints.length !== 4) {
          throw new Error("Select 4 ordered corners for 4-point perspective rectification.");
        }
        const res = await api.calibrateManual({
          inspection_id: inspectionId,
          mode: "manual_four_point",
          reference_size_mm: referenceSizeMm,
          height_mm: rectHeightMm,
          points: calPoints,
        });
        setCalResult(res);
      } else {
        const res = await api.calibrateManual({
          inspection_id: inspectionId,
          mode: "uncalibrated",
          reference_size_mm: referenceSizeMm,
        });
        setCalResult(res);
      }
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setCalibrating(false);
    }
  };

  const handleStartAnalysis = async () => {
    if (!inspectionId) return;
    setErrorMsg(null);
    try {
      setJobState({ status: "queued", stage: "Submitting analysis job...", progress_pct: 5 });
      await api.startAnalysis(inspectionId, {
        model_name: selectedModel,
        analysis_mode: analysisMode,
        device_mode: deviceMode,
        patch_size: patchSize,
        patch_overlap: patchOverlap,
      });

      // Poll real backend job status until completed or failed
      const poll = async () => {
        try {
          const st = await api.getAnalysisStatus(inspectionId);
          setJobState(st);
          if (st.status === "completed") {
            setStep(5);
            return;
          }
          if (st.status === "failed") {
            setErrorMsg(st.error_message || "Analysis job failed.");
            return;
          }
          setTimeout(poll, 900);
        } catch (err: any) {
          setJobState(null);
          setErrorMsg(err.message);
        }
      };
      setTimeout(poll, 700);
    } catch (err: any) {
      setJobState(null);
      setErrorMsg(err.message);
    }
  };

  const steps = [
    "1. Inspection Info",
    "2. Capture / Upload",
    "3. Quality & Calibration",
    "4. AI Analysis",
    "5. Review & Save",
  ];

  return (
    <div className="space-y-4 max-w-5xl mx-auto">
      {/* Step Progress Indicator */}
      <div className="eng-card p-3">
        <div className="grid grid-cols-1 min-[400px]:grid-cols-2 md:grid-cols-5 gap-2">
          {steps.map((lbl, idx) => {
            const num = idx + 1;
            const active = step === num;
            const done = step > num;
            return (
              <div
                key={lbl}
                className={`px-3 py-2 rounded border text-xs font-medium flex items-center gap-1.5 ${
                  active
                    ? "bg-[#203647] text-white border-[#203647]"
                    : done
                    ? "bg-[#EAF4EE] text-[#36754B] border-[#BBD9C6]"
                    : "bg-[#F5F6F8] text-[#64748B] border-[#DCE1E7]"
                }`}
              >
                {done && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
                <span className="leading-snug">{lbl}</span>
              </div>
            );
          })}
        </div>
        {inspectionId && (
          <div className="mt-2 text-xs text-[#64748B]">
            Active Inspection ID: <span className="font-semibold text-[#1F2937]">{inspectionId}</span>
          </div>
        )}
      </div>

      {errorMsg && (
        <div className="p-3 rounded border border-[#E8B7B7] bg-[#FBECEC] text-[#B83A3A] text-xs flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Step 1: Inspection Information */}
      {step === 1 && (
        <form onSubmit={handleCreateInspection} className="eng-card p-5 space-y-4">
          <h2 className="text-base font-semibold">Step 1: Structural Inspection Details</h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Project Name *</label>
              <input className="eng-input" value={projectName} onChange={(e) => setProjectName(e.target.value)} required />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Building / Structure Name *</label>
              <input
                className="eng-input"
                placeholder="e.g., Civil Engineering Block B"
                value={buildingName}
                onChange={(e) => setBuildingName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Inspection Location *</label>
              <input
                className="eng-input"
                placeholder="e.g., Ground Floor North Wall"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Structural Member ID *</label>
              <input
                className="eng-input"
                placeholder="e.g., W-04 or COL-B2"
                value={memberCode}
                onChange={(e) => setMemberCode(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Structural Member Type *</label>
              <select className="eng-input" value={memberType} onChange={(e) => setMemberType(e.target.value)}>
                {MEMBER_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Inspector Name *</label>
              <input className="eng-input" value={inspectorName} onChange={(e) => setInspectorName(e.target.value)} required />
            </div>
          </div>

          <button
            type="button"
            onClick={() => setShowOptional((s) => !s)}
            className="text-xs font-medium text-[#315D78] flex items-center gap-1"
          >
            {showOptional ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            <span>Optional Material, Environmental & Timestamp Metadata</span>
          </button>

          {showOptional && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-[#DCE1E7]">
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">Inspection Date & Time</label>
                <input
                  type="datetime-local"
                  className="eng-input"
                  value={inspectionDatetime}
                  onChange={(e) => setInspectionDatetime(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">Material Type</label>
                <input className="eng-input" value={materialType} onChange={(e) => setMaterialType(e.target.value)} />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">Surface Condition</label>
                <input className="eng-input" value={surfaceCondition} onChange={(e) => setSurfaceCondition(e.target.value)} />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">Environmental Observations</label>
                <input
                  className="eng-input"
                  placeholder="e.g., Dampness, efflorescence, ambient temperature"
                  value={environmentalNotes}
                  onChange={(e) => setEnvironmentalNotes(e.target.value)}
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-[#64748B] mb-1">Additional Notes</label>
                <textarea
                  rows={2}
                  className="eng-input"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>
            </div>
          )}

          <div className="flex justify-end pt-2">
            <button type="submit" disabled={creating} className="btn-primary px-5 py-2 text-sm">
              {creating ? "Creating Record..." : "Continue to Image Capture / Upload →"}
            </button>
          </div>
        </form>
      )}

      {/* Step 2: Capture or Upload */}
      {step === 2 && (
        <div className="eng-card p-5 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold">Step 2: Capture or Upload Inspection Photograph</h2>
              <p className="text-xs text-[#64748B]">
                Supported formats: JPG, JPEG, PNG, WEBP. Original resolution is preserved for crack measurement.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <a
                href="/api/calibration/printable-marker?size_mm=50&marker_type=aruco&format=pdf"
                download="CrackSHM_ArUco_DICT4X4_50mm.pdf"
                className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> 50 mm ArUco Sheet (PDF)
              </a>
              <a
                href="/api/calibration/printable-marker?size_mm=20&marker_type=aruco&format=pdf"
                download="CrackSHM_ArUco_DICT4X4_20mm.pdf"
                className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> 20 mm Close-Up Sheet (PDF)
              </a>
            </div>
          </div>

          {/* Camera capture widget */}
          <div className={searchParams.get("source") === "camera" ? "ring-2 ring-[#315D78] rounded p-3" : ""}>
            <CameraCapture
              onCaptureConfirm={(file) => handleFileUpload(file)}
              onFallbackFileSelect={(file) => handleFileUpload(file)}
            />
          </div>

          {/* Drag and drop zone */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              const f = e.dataTransfer.files?.[0];
              if (f) handleFileUpload(f);
            }}
            className={`border-2 border-dashed rounded p-6 text-center transition-colors ${
              dragActive ? "border-[#315D78] bg-slate-50" : "border-[#DCE1E7]"
            }`}
          >
            <Upload className="w-7 h-7 text-[#64748B] mx-auto mb-2" />
            <div className="text-sm font-medium">Drag and drop concrete crack photograph here</div>
            <div className="text-xs text-[#64748B] mt-1">or browse from your computer / mobile photo gallery</div>
            <label className="btn-secondary px-4 py-1.5 text-xs inline-block mt-3 cursor-pointer">
              Browse Files
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleFileUpload(f);
                  e.target.value = "";
                }}
              />
            </label>
          </div>

          {uploading && <div className="text-xs text-[#315D78] font-medium">Uploading and running OpenCV quality check...</div>}

          {uploadedInfo && (
            <div className="border border-[#DCE1E7] rounded p-4 bg-[#F5F6F8] space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
                <img
                  src={`${uploadedInfo.thumbnail_url}?t=${uploadedInfo.uploaded_at}`}
                  alt="Uploaded preview"
                  className="w-full max-h-48 object-contain rounded border border-[#DCE1E7] bg-white"
                />
                <div className="md:col-span-2 space-y-1.5 text-xs">
                  <div className="font-semibold text-sm">{uploadedInfo.original_filename}</div>
                  <div>
                    Resolution: <b>{uploadedInfo.width_px} × {uploadedInfo.height_px} px</b> • Size:{" "}
                    <b>{(uploadedInfo.file_size_bytes / 1024).toFixed(1)} KB</b>
                  </div>
                  <div>
                    Quality Status:{" "}
                    <span
                      className={`font-semibold uppercase ${
                        uploadedInfo.quality.status === "acceptable"
                          ? "text-[#36754B]"
                          : uploadedInfo.quality.status === "warning"
                          ? "text-[#B7812D]"
                          : "text-[#B83A3A]"
                      }`}
                    >
                      {uploadedInfo.quality.status}
                    </span>{" "}
                    — {uploadedInfo.quality.summary_message}
                  </div>
                  <div>
                    Laplacian Blur: {uploadedInfo.quality.metrics.blur_laplacian} • Brightness:{" "}
                    {uploadedInfo.quality.metrics.mean_brightness}/255 • RMS Contrast:{" "}
                    {uploadedInfo.quality.metrics.rms_contrast}
                  </div>
                </div>
              </div>
              <div className="flex justify-end">
                <button type="button" onClick={() => setStep(3)} className="btn-primary px-5 py-2 text-sm">
                  Proceed to Quality & Calibration →
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Step 3: Quality & Calibration */}
      {step === 3 && uploadedInfo && (
        <div className="eng-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold">Step 3: Image Quality Verification & Physical Calibration</h2>
            <button type="button" onClick={() => setStep(2)} className="btn-secondary px-3 py-1.5 text-xs">
              ← Capture Another Photo
            </button>
          </div>

          {/* Quality warnings */}
          {uploadedInfo.quality.warnings.length > 0 && (
            <div className="p-3 rounded border border-[#E8D0A7] bg-[#FBF4E8] text-xs text-[#926116] space-y-1">
              <div className="font-semibold">Recorded Quality Observations:</div>
              <ul className="list-disc pl-5 space-y-0.5">
                {uploadedInfo.quality.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Calibration mode selector */}
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-2">
            {(
              [
                ["automatic_qr", "Mode A: Auto Marker (ArUco 4×4 / QR)", QrCode],
                ["manual_two_point", "Mode B1: Manual 2-Point", Ruler],
                ["manual_four_point", "Mode B2: 4-Point Rectify", Ruler],
                ["uncalibrated", "Mode C: Uncalibrated", AlertTriangle],
              ] as const
            ).map(([mId, mLabel, Icon]) => (
              <button
                key={mId}
                type="button"
                onClick={() => {
                  setCalMode(mId);
                  setCalPoints([]);
                  setCalResult(null);
                }}
                className={`p-3 rounded border text-left text-xs flex items-center gap-2 ${
                  calMode === mId
                    ? "bg-[#203647] text-white border-[#203647]"
                    : "bg-white text-[#1F2937] border-[#DCE1E7] hover:bg-slate-50"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="font-medium">{mLabel}</span>
              </button>
            ))}
          </div>

          {calMode !== "uncalibrated" && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">
                  {calMode === "manual_four_point" ? "Reference Width (mm)" : "Black-Square / Reference Dimension (mm)"}
                </label>
                <div className="flex gap-1.5">
                  <input
                    type="number"
                    step="0.5"
                    min="1"
                    className="eng-input"
                    value={referenceSizeMm}
                    onChange={(e) => setReferenceSizeMm(Number(e.target.value))}
                  />
                  <button
                    type="button"
                    onClick={() => setReferenceSizeMm(50)}
                    className={`px-2.5 py-1 text-xs rounded border shrink-0 ${
                      referenceSizeMm === 50 ? "bg-[#203647] text-white border-[#203647]" : "btn-secondary"
                    }`}
                  >
                    50 mm
                  </button>
                  <button
                    type="button"
                    onClick={() => setReferenceSizeMm(20)}
                    className={`px-2.5 py-1 text-xs rounded border shrink-0 ${
                      referenceSizeMm === 20 ? "bg-[#203647] text-white border-[#203647]" : "btn-secondary"
                    }`}
                  >
                    20 mm
                  </button>
                </div>
              </div>
              {calMode === "manual_four_point" && (
                <div>
                  <label className="block text-xs font-medium text-[#64748B] mb-1">Reference Height (mm)</label>
                  <input
                    type="number"
                    step="0.5"
                    min="1"
                    className="eng-input"
                    value={rectHeightMm}
                    onChange={(e) => setRectHeightMm(Number(e.target.value))}
                  />
                </div>
              )}
              <div>
                <button
                  type="button"
                  disabled={calibrating}
                  onClick={handleRunCalibration}
                  className="btn-primary px-4 py-2 text-xs w-full sm:w-auto"
                >
                  {calibrating ? "Calibrating..." : "Apply Calibration"}
                </button>
              </div>
            </div>
          )}

          {calMode === "uncalibrated" && (
            <div className="p-3 rounded border border-[#DCE1E7] bg-[#F5F6F8] text-xs space-y-2">
              <p>
                In <b>Uncalibrated Mode</b>, CrackSHM detects cracks, generates segmentation masks, and computes pixel
                measurements and crack coverage percentage. Physical width (mm) and length (mm) will be marked unavailable.
              </p>
              <button
                type="button"
                disabled={calibrating}
                onClick={handleRunCalibration}
                className="btn-primary px-4 py-2 text-xs"
              >
                Confirm Uncalibrated Analysis
              </button>
            </div>
          )}

          {(calMode === "manual_two_point" || calMode === "manual_four_point") && (
            <CalibrationCanvas
              imageUrl={uploadedInfo.original_url}
              mode={calMode === "manual_two_point" ? "two_point" : "four_point"}
              points={calPoints}
              onPointsChange={setCalPoints}
              referenceSizeMm={referenceSizeMm}
            />
          )}

          {calResult && (
            <div className="p-3 rounded border border-[#BBD9C6] bg-[#EAF4EE] text-xs text-[#265436] space-y-1">
              <div className="font-semibold">
                Calibration Saved ({calResult.mode}) — Status: {calResult.status}
              </div>
              {calResult.scale_mm_per_px && (
                <div>
                  Scale: <b>{calResult.scale_mm_per_px.toFixed(5)} mm/px</b> • Reference:{" "}
                  {calResult.reference_size_mm} mm ({calResult.reference_px_distance} px) • Perspective Rectified:{" "}
                  {calResult.perspective_applied ? "Yes" : "No"}
                </div>
              )}
              {calResult.notes && <div>{calResult.notes}</div>}
              {calResult.limitations && <div className="text-[11px] opacity-90">Note: {calResult.limitations}</div>}
            </div>
          )}

          <div className="flex flex-wrap gap-2 justify-between pt-2">
            <button type="button" onClick={() => setStep(2)} className="btn-secondary px-4 py-2 text-xs">
              ← Back
            </button>
            <button type="button" onClick={() => setStep(4)} className="btn-primary px-5 py-2 text-sm">
              Continue to AI Analysis →
            </button>
          </div>
        </div>
      )}

      {/* Step 4: Run AI Analysis */}
      {step === 4 && (
        <div className="eng-card p-5 space-y-4">
          <h2 className="text-base font-semibold">Step 4: Run Local AI Crack Segmentation</h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Segmentation Model</label>
              <select
                className="eng-input"
                value={selectedModel}
                onChange={(e) => {
                  setSelectedModel(e.target.value);
                  if (e.target.value === "yolov8_seg" && analysisMode === "hairline") setAnalysisMode("standard");
                }}
              >
                {Object.values(modelsStatus?.models ?? {}).map((m: any) => (
                  <option key={m.model_id} value={m.model_id} disabled={!m.available}>
                    {m.display_name}{m.available ? "" : " (Unavailable)"}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Analysis Mode</label>
              <select
                className="eng-input"
                value={analysisMode}
                onChange={(e) => setAnalysisMode(e.target.value as any)}
              >
                <option value="standard">Standard Analysis</option>
                <option value="high_detail">High Detail {selectedModel === "yolov8_seg" ? "(tiled)" : "(multi-scale)"}</option>
                {selectedModel !== "yolov8_seg" && <option value="hairline">Hairline Review</option>}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#64748B] mb-1">Compute Device</label>
              <select
                className="eng-input"
                value={deviceMode}
                onChange={(e) => setDeviceMode(e.target.value as any)}
              >
                <option value="auto">
                  Auto ({modelsStatus?.cuda_available ? `CUDA: ${modelsStatus.gpu?.name}` : "CPU"})
                </option>
                <option value="cuda" disabled={!modelsStatus?.cuda_available}>
                  NVIDIA CUDA GPU
                </option>
                <option value="cpu">CPU Fallback</option>
              </select>
            </div>
          </div>

          <ValidationSummary model={modelsStatus?.models?.[selectedModel]} />
          {analysisMode === "hairline" && (
            <p className="text-xs">An extra contrast-enhanced pass flags possible fine cracks in amber. Only the standard mask contributes to measurements.</p>
          )}
          {analysisMode === "high_detail" && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-3 rounded bg-[#F5F6F8] border border-[#DCE1E7]">
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">Patch Size (px)</label>
                <input
                  type="number"
                  min={256}
                  max={1024}
                  step={64}
                  className="eng-input"
                  value={patchSize}
                  onChange={(e) => setPatchSize(Number(e.target.value))}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#64748B] mb-1">Patch Overlap Ratio (0.10 – 0.60)</label>
                <input
                  type="number"
                  min={0.1}
                  max={0.6}
                  step={0.05}
                  className="eng-input"
                  value={patchOverlap}
                  onChange={(e) => setPatchOverlap(Number(e.target.value))}
                />
              </div>
            </div>
          )}

          {jobState && (
            <div className="p-4 rounded border border-[#DCE1E7] bg-[#F5F6F8] space-y-2">
              <div className="flex justify-between text-xs font-medium">
                <span>{jobState.stage}</span>
                <span>{jobState.progress_pct}%</span>
              </div>
              <div className="w-full h-2 bg-slate-200 rounded overflow-hidden">
                <div
                  className="h-full bg-[#315D78] transition-all duration-300"
                  style={{ width: `${jobState.progress_pct}%` }}
                />
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-2 justify-between pt-2">
            <button type="button" onClick={() => setStep(3)} className="btn-secondary px-4 py-2 text-xs">
              ← Back to Calibration
            </button>
            <button
              type="button"
              disabled={jobState?.status === "queued" || jobState?.status === "running"}
              onClick={handleStartAnalysis}
              className="btn-primary px-5 py-2 text-sm flex items-center gap-2"
            >
              <Play className="w-4 h-4" />
              <span>
                {jobState?.status === "running" || jobState?.status === "queued"
                  ? "Analysing..."
                  : "Run AI Crack Analysis"}
              </span>
            </button>
          </div>
        </div>
      )}

      {/* Step 5: Review & Save */}
      {step === 5 && inspectionId && (
        <div className="eng-card p-6 text-center space-y-4">
          <CheckCircle2 className="w-10 h-10 text-[#36754B] mx-auto" />
          <h2 className="text-lg font-semibold">Inspection Analysis Completed & Saved</h2>
          <p className="text-sm text-[#64748B] max-w-lg mx-auto">
            Inspection <b>{inspectionId}</b> has been segmented, skeletonized, measured, classified, and stored in the
            database. Open the Analysis Results workspace to inspect masks, perform manual corrections, or export the A4
            PDF report.
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate(`/inspections/${inspectionId}/results`)}
              className="btn-primary px-5 py-2 text-sm"
            >
              Open Analysis Results Workspace
            </button>
            <a
              href={`/api/inspections/${inspectionId}/report/pdf`}
              className="btn-secondary px-4 py-2 text-sm"
            >
              Download PDF Report
            </a>
          </div>
        </div>
      )}
    </div>
  );
};
