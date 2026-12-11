export type PriorityLevel = "Low" | "Moderate" | "High" | "Review required" | "Unclassified";

export interface QualityMetrics {
  width_px: number;
  height_px: number;
  blur_laplacian: number;
  mean_brightness: number;
  rms_contrast: number;
  underexposed_pct: number;
  overexposed_pct: number;
  perspective_skew_ratio: number | null;
}

export interface QualityReport {
  status: "acceptable" | "warning" | "poor";
  summary_message: string;
  marker_visible: boolean;
  marker_corners: number[][] | null;
  metrics: QualityMetrics;
  warnings: string[];
}

export interface CalibrationRecord {
  id: number;
  mode: string;
  status: string;
  reference_size_mm: number | null;
  reference_px_distance: number | null;
  scale_mm_per_px: number | null;
  marker_corners: number[][] | null;
  perspective_applied: boolean;
  rectified_width_px: number | null;
  rectified_height_px: number | null;
  notes: string | null;
  limitations: string | null;
  rectified_url: string | null;
}

export interface InspectionSummary {
  id: string;
  project_name: string;
  building_name: string;
  inspection_location: string;
  member_code: string;
  member_type: string;
  inspector_name: string;
  inspection_datetime: string | null;
  material_type: string;
  surface_condition: string;
  environmental_notes: string | null;
  notes: string | null;
  status: string;
  priority: PriorityLevel;
  requires_review: boolean;
  calibration_status: string;
  quality_warnings: string[];
  created_at: string | null;
  updated_at: string | null;
  image: {
    id: number;
    original_filename: string;
    width_px: number;
    height_px: number;
    file_size_bytes: number;
    quality_status: string;
    quality_metrics: QualityMetrics;
    quality_warnings: string[];
    thumbnail_url: string;
    original_url: string;
  } | null;
  calibration: CalibrationRecord | null;
  current_version: AnalysisVersionSummary | null;
}

export interface AnalysisVersionSummary {
  id: number;
  version_number: number;
  source_type: string;
  model_name: string;
  model_version: string;
  device_used: string;
  analysis_mode: string;
  inference_duration_ms: number;
  confidence_available?: boolean;
  mean_confidence?: number | null;
  crack_count: number;
  network_count?: number;
  min_width_px?: number | null;
  max_width_px: number | null;
  avg_width_px: number | null;
  median_width_px?: number | null;
  total_length_px: number;
  total_area_px: number;
  min_width_mm?: number | null;
  max_width_mm: number | null;
  avg_width_mm: number | null;
  median_width_mm?: number | null;
  total_length_mm: number | null;
  total_area_mm2: number | null;
  crack_coverage_pct: number;
  dominant_angle_deg: number | null;
  geometric_pattern: string;
  inspection_priority: PriorityLevel;
  scale_mm_per_px?: number | null;
  calibration_mode?: string;
  is_calibrated: boolean;
  crack_depth?: string;
  warnings?: string[];
  is_manually_corrected: boolean;
  corrected_at?: string | null;
  created_at: string | null;
  width_px?: number | null;
  height_px?: number | null;
  roi_polygon?: number[][] | null;
  rule_snapshot?: Record<string, unknown>;
  preprocessing_params?: Record<string, unknown>;
}

export interface CrackMeasurementItem {
  id: number;
  crack_label: string;
  component_index: number;
  min_width_px: number | null;
  max_width_px: number | null;
  avg_width_px: number | null;
  median_width_px: number | null;
  min_width_mm: number | null;
  max_width_mm: number | null;
  avg_width_mm: number | null;
  median_width_mm: number | null;
  length_px: number;
  length_mm: number | null;
  area_px: number;
  area_mm2: number | null;
  orientation_deg: number | null;
  orientation_class: string;
  geometric_pattern: string;
  endpoint_count: number;
  junction_count: number;
  branch_count: number;
  confidence: number | null;
  bbox: number[];
  centroid: number[];
  priority: PriorityLevel;
  warnings: string[];
  width_profile: number[];
}

export interface AnalysisResultsResponse {
  inspection: InspectionSummary;
  version: AnalysisVersionSummary | null;
  versions: Array<{
    id: number;
    version_number: number;
    source_type: string;
    is_manually_corrected: boolean;
    is_current: boolean;
    inspection_priority: PriorityLevel;
    crack_count: number;
    max_width_mm: number | null;
    created_at: string | null;
  }>;
  cracks: CrackMeasurementItem[];
  visualizations: Record<string, string>;
}

export interface DashboardStats {
  total_inspections: number;
  total_crack_components: number;
  low_priority_count: number;
  moderate_priority_count: number;
  high_priority_count: number;
  requires_review_count: number;
  pending_count: number;
  avg_calibrated_width_mm: number | null;
  calibrated_record_count: number;
  most_recent_inspection: InspectionSummary | null;
  recent_inspections: InspectionSummary[];
  charts: {
    inspections_over_time: Array<{ date: string; count: number }>;
    priority_distribution: Array<{ name: string; value: number; color: string }>;
    width_trends: Array<{ label: string; max_width_mm: number; avg_width_mm: number | null }>;
    length_trends: Array<{ label: string; total_length_mm: number }>;
  };
}
