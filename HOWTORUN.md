# How to run CrackSHM

[Repository](https://github.com/25cp427-byte/crack-analysis) · [Model setup](https://github.com/25cp427-byte/crack-analysis/blob/main/docs/MODEL_SETUP.md) · [Troubleshooting](#troubleshooting)

## Already installed on this Windows laptop

If [the dashboard](http://127.0.0.1:5173/) already opens, use it directly. Otherwise open PowerShell and run the following once per session.

```powershell
Set-Location H:\Crack
.\start.ps1
```

Keep the terminal open. Use Ctrl+C to stop this launcher. Training runs separately. Starting the app does not start or resume training.

The launcher makes the frontend available on your local network. Open the **Network** URL printed by Vite on a phone connected to the same Wi-Fi. The frontend proxies API requests to the backend on this computer. Use `-LocalOnly` to limit the frontend to this computer or `-Reload` for automatic backend reloads. An existing API keeps its original network settings.

## First installation on another Windows computer

Use a standard x64 CPython release from 3.10 through 3.14, Node.js 22 LTS with npm, Git and Git LFS. Run commands in PowerShell. Setup needs internet access. The example clones to your home directory. Skip cloning if you already have a checkout.

```powershell
python --version
node --version
npm.cmd --version
git --version
git lfs version
git lfs install
Set-Location $HOME
git clone https://github.com/25cp427-byte/crack-analysis.git
Set-Location .\crack-analysis
```

Choose **one** setup path. Run subsequent commands from the checkout root, where setup.ps1 lives.

### NVIDIA GPU

```powershell
nvidia-smi
.\setup.ps1 -WithCuda
.\start.ps1
```

Use **Settings → Compute Device → Auto**. Auto prefers CUDA when available. If an allocation fails, the app can fall back to CPU. Check the device on the completed Results page. An NVIDIA entry in the dropdown alone does not confirm that inference ran on the GPU.

### CPU, Intel graphics or AMD graphics on Windows

```powershell
.\setup.ps1 -CpuOnly
.\start.ps1
```

Select **CPU** in Settings to explicitly use the processor. Standard mode is the quickest starting point. This app exposes CPU and NVIDIA CUDA inference. The Windows scripts do not configure AMD or Intel GPU acceleration.

### Local-only startup in two PowerShell terminals

After setup, open both terminals in the checkout root. Stop any previous instance first. In terminal 1 run the API. The optional local CUDA directory below exists on the training laptop. Fresh installations use the virtual environment.

```powershell
if ((Test-Path .\datasets\processed\cuda\torch\lib\torch_cuda.dll) -and (Test-Path .\datasets\processed\cuda\torchvision\_C.pyd)) {
    $env:PYTHONPATH = (Resolve-Path .\datasets\processed\cuda).Path
}
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In terminal 2 run the web interface. Use Ctrl+C in each terminal to stop.

```powershell
Set-Location frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

### Phone or tablet on the same private Wi-Fi

Run `.\start.ps1` on the computer and open the **Network** URL printed by Vite on your phone. If Vite lists several addresses, use the one for your active Wi-Fi adapter. Inference runs on the computer. Use file upload if camera access is unavailable. Do not expose the development servers to the public internet.

For HTTPS, provision a trusted certificate matching the host and its private key at `frontend/certs/dev-cert.pem` and `frontend/certs/dev-key.pem`. Keep the key private. Run `.\start.ps1 -Https` and check the actual URL printed by Vite. The launcher stops if either certificate file is missing.

## Verify the running app

In a second PowerShell window, check both the API and the frontend proxy.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
$api = 'http://127.0.0.1:5173/api'
$status = Invoke-RestMethod "$api/models/status"
$status.cuda_available
$status.gpu
$status.models.PSObject.Properties.Value | Format-Table display_name, available, loaded_device
(Invoke-RestMethod "$api/settings").settings | Select-Object default_model, device_mode, analysis_mode, segmentation_threshold, patch_size, patch_overlap
```

Expect health status **ok** and a connected database. A blank loaded device is normal before the first prediction. [Settings](http://127.0.0.1:5173/settings) shows available weights. [API documentation](http://127.0.0.1:8000/docs) lists the endpoints.

## Select a model and run an inspection

| Intended use | Model | Availability |
|---|---|---|
| Review crack width | CrackQR SegFormer-B0 | setup.ps1 downloads the baseline |
| Review affected area | YOLOv8m-Seg with SAHI | Optional. Supply trusted crack segmentation weights at `models/yolov8/best.pt`. [Source and checksums](https://github.com/25cp427-byte/crack-analysis/blob/main/models/yolov8/OpenSistemas-source.txt) |
| Test the custom model | CrackSHM SegFormer-B0 epoch 29 | Bundled with its validation JSON in `models/segformer` |

These roles are suggested workflows. Each run uses one model for its mask and measurements. The application does not automatically combine width from one run with area from another.

1. Open Settings. Choose the model and Auto or CPU, then save preferences. For epoch 29 try High Detail with 512-pixel tiles and 0.25 overlap. Its model-specific threshold is 0.30. The general segmentation threshold does not override that default in a new inspection.
2. Open [New Inspection](http://127.0.0.1:5173/inspections/new), enter member details and upload a sharp, evenly lit photo. For a first test use `datasets/samples/crackqr_mr.jpg` if present.
3. Calibrate using the actual marker dimensions or a known distance in the same plane. Without a verified scale, use pixel units.
4. Run Standard for speed or High Detail for overlapping tiles. SegFormer also offers Hairline Review. Amber candidates are excluded from measurements until manually traced and saved.
5. Compare Original and Overlay, inspect warnings and confirm the model, version and device. Export the selected version from Results. Keep a backup of the entire `storage` directory with the API stopped, including the SQLite database and image files.

Epoch 29 scored 92.47% IoU and 96.09% Dice on 150 synthetic validation images. [Held-out results](docs/EPOCH29.md) reached 92.64% IoU and 96.18% Dice on 150 separate synthetic images. Field accuracy and physical measurement accuracy remain unverified. A single photo cannot establish crack depth or structural safety.

## Troubleshooting

| Symptom | Remedy |
|---|---|
| Setup cannot find compatible Python | Install x64 CPython 3.10–3.14. Setup can find it through PATH or the Windows Python launcher. If setup reports that `backend\.venv` uses an unsupported interpreter, rename that folder to keep a backup and run setup again. |
| PowerShell cannot find a script | Run `Get-Location` and `Get-ChildItem setup.ps1,start.ps1` from the checkout root. Review scripts before running. If policy blocks execution, use an approved signed script or ask your administrator. |
| Python or npm missing | Check `Get-Command python,node,npm.cmd`. Install missing prerequisites and reopen PowerShell. Use npm.cmd on Windows. |
| Setup reports success after an error | Check the first failed pip or npm command. Run `.\backend\.venv\Scripts\python.exe -m pip check` and the frontend build below. Resolve the failure before launching. |
| API offline or dashboard shows a proxy error | Check port 8000 directly with the health command. If it fails, start the API in terminal 1 to see the traceback. If it succeeds, check the Vite URL and proxy. |
| Address already in use | Run `Get-NetTCPConnection -LocalPort 8000,5173 -State Listen`. Reuse a healthy instance or stop its own launcher with Ctrl+C. Avoid stopping unrelated Python processes or training. |
| NVIDIA disabled or Auto shows CPU | Check `nvidia-smi` and the running API status above. If the driver works but the virtual environment has CPU-only PyTorch, follow the CUDA repair below. Restart the API and reload Settings. |
| GPU memory exhausted | Close other GPU workloads when practical, use Standard or select CPU. If training is running, leave it alone and run inspection on CPU. |
| Epoch 29 missing | Verify both files with the checksum command below. Restore the matching weights and JSON from the same trusted Git revision and restart the API. Epochs 6 and 13 are retired. |
| YOLO unavailable | Confirm `models/yolov8/best.pt` is a trusted crack-specific segmentation checkpoint. Generic object detection weights are unsuitable. Use CrackQR or epoch 29 while YOLO is unavailable. |
| Faint lines missed or paint detected | Retake the image in even light. Compare SegFormer Hairline Review with Original. Correct the mask manually before using measurements. |
| Width seems wrong or stays in pixels | Check scale, marker size, units and perspective. Recalibrate and rerun on the same image. |
| Phone cannot connect | Check the address, Wi-Fi network and Vite port. Loopback-only startup cannot serve a phone. Use a trusted private network or transfer the image to the computer. |
| Old results after changing preferences | Saved preferences affect new runs. Existing versions retain their original model and settings. Check the selected result version before exporting. |

### Verify the bundled model

```powershell
$stem = '.\models\segformer\crackshm_segformer_b0_v1_epoch029'
$meta = Get-Content "$stem.validation.json" -Raw | ConvertFrom-Json
if ((Get-FileHash "$stem.pth" -Algorithm SHA256).Hash -ne $meta.sha256) { throw 'Epoch 29 checksum mismatch' }
Write-Output 'Epoch 29 checksum matched'
```

### Repair an existing CPU-only environment for NVIDIA

First check the live API. On the training laptop start.ps1 may load CUDA from `datasets/processed/cuda` even when a standalone Python command shows CPU. Skip repair if the API already reports CUDA. Stop the app and wait for any training using the environment to finish before changing packages. Use the following matched versions with Python 3.11.

```powershell
$py = '.\backend\.venv\Scripts\python.exe'
& $py -m pip install --upgrade --force-reinstall torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
& $py -m pip check
& $py -c "import torch; print(torch.__version__, torch.cuda.is_available())"
.\start.ps1
```

### Developer checks

Run these from the checkout root. The focused tests use synthetic inputs. Use a separate database and storage folder for full API workflow tests.

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend/tests/test_hairline.py -q
npm.cmd --prefix frontend run build
```

Training is optional. See the [training notes](https://github.com/25cp427-byte/crack-analysis/blob/main/docs/PHASE5_RUN.md) for the original environment and dataset preparation. Do not launch a second trainer against an active checkpoint directory.
