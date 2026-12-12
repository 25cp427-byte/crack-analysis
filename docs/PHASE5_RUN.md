# Local Phase 5 training

The active copy is H:\Crack. Run commands from there. Leave the original pretrained model untouched. The original Git working tree was clean when inspected with git --work-tree=. status. The supplied backend, React application, checkpoint, calibration, skeleton analysis, manual correction and reporting remain in place. The supplied dataset contained sample images and five generator archives, with no full training split. The original training script expects simple images/masks folders and does not handle visibility or invalid regions.

## Environment

Windows, Python 3.11.9, Ryzen 7 7435HS, 23.7 GiB RAM, RTX 3050 A 4 GiB. Backend uses torch 2.9.1 CPU. Training adds torch 2.9.1 cu128 and torchvision 0.24.1 cu128 using PYTHONPATH. No global packages or drivers changed. The backend environment has both OpenCV distributions installed. The imported cv2 reported 4.14.0 with ArUco. Avoid reinstalling one package on top of the other.

Only when rebuilding missing dependencies, use

~~~powershell
Set-Location H:\Crack
backend\.venv\Scripts\python -m pip install --no-deps --target datasets/processed/deps resvg-py==0.5.0
backend\.venv\Scripts\python -m pip install --no-deps --target datasets/processed/cuda --index-url https://download.pytorch.org/whl/cu128 torch==2.9.1 torchvision==0.24.1
~~~

## Generation and training

Run a single writer per dataset. Check the progress folder and current process before restarting. The following command resumes after interruption. It skips complete parents, runs audit and baseline if absent, and resumes the latest completed training epoch.

~~~powershell
Set-Location H:\Crack
.\training\run_phase5.ps1
~~~

Use -CPU if CUDA is unavailable. The launcher uses datasets/processed/production and models/segformer/crackshm_v1. Training checkpoints contain optimizer, scheduler, AMP state and the manifest hash. Run training/finetune.py --help for patch size, accumulation, learning rate and other overrides. An interrupted epoch restarts from the previous saved epoch. No smoke weights should be deployed.

The generator reads the original Phase 5 archive, uses resvg at 96 DPI on Windows and skips PDF previews. It keeps the supplied SVG geometry, projective mapping, visibility masks and quality flags. Production seed 42032 for geometry separates the masters from the smoke test. The augmentation seed is 42030. Default production uses 350/75/75 parents with two realistic variants each (700/150/150 images), 3072 to 4096 pixels, original relative weights among eligible categories, and explicit 20 or 50 mm markers. The provisional aggregate crop and both damp derivatives are excluded. No stress variants in this production configuration. The projected five-pixel rule only screens sections. Check measurements.csv and quality_flags before using widths. The physical boundary annotations are independent of supervised visibility masks. Narrow features can disappear. No real inspection photos enter training.

For a different output use training/phase5.py NEW_DIRECTORY optional_override.json. The optional JSON merges top-level Phase 5 settings. Use a new directory after changing seeds, split logic or source assets. Running without arguments generates the six-image smoke data only. The audit checks image hashes, dHash similarity, split identity, masks, projection and endpoint lengths. Its dHash threshold cannot exclude every near duplicate.

## Preflight evidence

The isolated baseline backend suite passed 11 tests. Smoke generation made 36 masters, six images, four training and two validation. Six markers decoded. Only one of 24 sections passed screening. The original validation IoU at 0.5 was 0.004514. Fixed-patch training resumed from step 20 and reached step 60 with loss 0.4021 and patch IoU 0.4839. This is evidence of learning with incomplete memorization. The two-epoch CPU run including negatives reached validation IoU 0.2903 at 0.9. These thresholds differ and the sample is tiny. No production superiority or structural accuracy follows.

The complete production audit, validation selection and independent evaluation must finish before considering promotion. Calibration-only experiments using true endpoints must remain separate. The existing EDT maximum remains a baseline. RGB imagery cannot establish crack depth, load capacity or structural safety.

The first live process has a 30-epoch limit. The adaptive_run.py monitor continues from the completed epoch 30 checkpoint up to epoch 100 unless early stopping has triggered. Patience is 15 consecutive epochs without a new best validation IoU. Check datasets/processed/adaptive.log for continuation. Never start a duplicate trainer. Fresh launches and manual resumes now default to 100 total epochs.

## Production geometry correction

The Windows resvg-py 0.5.0 renderer uses the rounded 96 dpi intrinsic viewport when scaling millimetre SVGs. The original ideal projection missed 84 section centres at projected widths of at least five pixels. All 84 had already failed the original quality screening. Use production/corrected_projection.json keyed by sample ID for pixel queries, projected endpoints, marker corners and exact homographies after audit. Retain original physical widths. Use the original flags as conservative exclusions and recompute endpoint calibration errors from corrected endpoints. The original projected coordinates and calibration-only errors in the raw files are superseded. No change to RGB or masks. Never supply these corrections to field inference.

Training uses four CPU patch preparation workers with ordered prefetch and CUDA mixed precision on the RTX 3050. Logs are in datasets/processed/early_baseline.log, audit.log and training1000e30.log.
