# Database Design

CrackSHM uses **SQLite** (`storage/crackshm.db`) managed via **SQLAlchemy ORM** (`backend/app/database/models.py`). Binary image and mask files are stored on disk under `storage/` while metadata and measurements are persisted relationally.

## Core Tables & Relationships

- **`structures`** (`1 → N` `structural_members`): Building or infrastructure asset metadata.
- **`structural_members`** (`1 → N` `inspections`): Individual beams, columns, walls, slabs, or bridge decks tracked across repeat visits via `member_code`.
- **`inspections`**: Master inspection record (`id` formatted `INS-YYYYMMDD-XXXXXX`, inspector, location, material, surface condition, status, priority, `requires_review`, `calibration_status`).
- **`uploaded_images`** (`N → 1` `inspections`): Original & oriented paths, thumbnail path, pixel dimensions, EXIF orientation, and quality metrics JSON.
- **`calibration_records`** (`N → 1` `inspections`): Calibration mode (`automatic_qr`, `manual_two_point`, `manual_four_point`, `uncalibrated`), `reference_size_mm`, `scale_mm_per_px`, perspective flag, and rectified image path.
- **`analysis_jobs`** (`N → 1` `inspections`): Real background job state (`queued`, `running`, `completed`, `failed`), stage message, progress percentage, and error text.
- **`analysis_versions`** (`N → 1` `inspections`): Immutable version snapshots (`v1`, `v2`, ...) preserving initial AI outputs alongside manual corrections (`is_manually_corrected`, `corrected_at`), aggregate crack metrics, visualization paths, and rule snapshots.
- **`segmentation_masks`** (`N → 1` `analysis_versions`): Paths to raw AI mask, refined mask, manually corrected mask, skeleton mask, and optional ROI polygon.
- **`crack_measurements`** (`N → 1` `analysis_versions`): Per-component metrics (`crack_label`, min/max/avg/median widths in px & mm, length, area, orientation, endpoints, junctions, branches, bbox, priority, warnings, width profile).
- **`inspection_classification_rules`**: Configurable screening thresholds stored with active snapshot tracking.
- **`historical_comparisons`**: Saved member progression comparisons, ORB alignment scores, and deltas.
- **`generated_reports`**: Audit records of generated PDF reports (`report_id`, `version_id`, `file_path`).
- **`application_settings`**: Persistent key-value JSON configuration.
