# CrackSHM UI and API audit
12 December 2026 • Local React and FastAPI prototype

## Findings before changes

| Priority | Reproduction or evidence | User impact |
|---|---|---|
| High | Open a previous result version and follow PDF, CSV, JSON or DXF. The client omitted version_id and the server always selected the current version. Live CSV and JSON returned HTTP 200 for a nonexistent version. | Downloads could disagree with the displayed measurements. |
| High | Select Re-run AI on an epoch 6 result. The request body was empty. | The configured default could replace the selected model and tiling settings. |
| High | Edit an old mask. The save endpoint recalculated against the current version. | Edits could be attributed to a different source. |
| Medium | Request results with a nonexistent version. The live route returned HTTP 200 and an empty result. | A missing version looked like an unfinished inspection. |
| Medium | Open Side-by-Side. It unmounted the canvas while leaving zoom, editing and layer controls active. Non-overlay modes could accept hidden edits. | Controls appeared functional without a visible effect. |
| Medium | The results shortcut selected the newest inspection even if it was a draft. The PDF and re-run actions appeared without a version. | An unfinished record could obscure completed results or trigger a failed request. |
| Medium | History, Reports and Compare requested only the first 50 or 100 records. History and Reports did not handle failed fetches. | Older records were unreachable and errors could look like empty data. |
| Medium | Settings omitted the prototype, offered unavailable YOLO weights and displayed a loading message on failure. API validation errors were coerced from objects to strings. | Model choices differed by screen and recovery guidance was missing. |

The live results page showed no horizontal viewport overflow at 1659 px. All ten returned image links responded with HTTP 200. No missing route was inferred from an empty result alone. No private photographs or inspection identifiers are included here.


## Changes applied

- Results and the four export routes take an optional version_id scoped to the selected inspection. Omitting it preserves the existing current-version behavior. Invalid explicit versions return 404. Exported filenames identify the version. PDF and JSON restrict image and calibration lookup to records created no later than the selected analysis.
- Results passes the selected version to every export. Historical masks are read-only. The updated client supplies base_version_id when saving, and a stale base returns 409. Older clients may omit this field. Re-run sends the selected model and mode with available patch and threshold settings. Results refreshes after completion and ignores obsolete responses.
- Side-by-Side hides canvas controls. Editing requires a visible loaded mask in Overlay or Binary Mask. Unchanged masks cannot be saved accidentally. Fullscreen follows browser state and failed image requests show feedback. The canvas discards late image callbacks after switching views.
- The Results shortcut filters out drafts. History has paging and request error handling. Reports and Compare retrieve completed records in pages. Settings uses the model registry and disables unavailable models. Validation details are readable, and polling failures release the busy state.

## Verification after changes

| Check | Observed result |
|---|---|
| Backend tests with separate SQLite database and storage | 12 passed in 202.86 seconds. Both the original and epoch 6 models ran on the sample photograph. |
| Two-version regression tests | All four historical exports resolved to v1 after v2 was saved. Current JSON returned v2. Foreign version IDs returned 404. Stale mask edits returned 409. |
| Local frontend proxy | The same missing-version requests for results, CSV and JSON changed from 200 to 404. All ten image URLs, health, models, dashboard, references, settings and filtered inspection list returned 200. |
| Browser | Confirmed all four versioned export URLs, disabled unchanged save, Side-by-Side, Before/After and restored Overlay controls. Settings offered epoch 6 and disabled unavailable YOLO. No browser errors in the test tab. |
| Frontend production build | TypeScript and Vite passed. The 744 kB main JS bundle triggered a size warning. |

## Limits and follow-up

The browser check used a desktop viewport. Mobile camera permissions, touch gestures, failure recovery under network loss, multi-page histories with more than 100 real records and concurrent writers were not exercised end to end. Historical image and calibration lookup uses timestamps because existing analysis records lack explicit links to those records. A future schema migration should capture those IDs. The stale-edit check is not a transactional lock. The audit did not assess model performance or physical measurement accuracy.

The active localhost API was restarted after confirming that no inspection jobs were running. The GPU training process was left running. Browser checks used a separate tab. No user inspection was changed for testing.
