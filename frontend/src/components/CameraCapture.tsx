import React, { useCallback, useEffect, useRef, useState } from "react";
import { Camera, RefreshCw, X, Check, RotateCcw, Upload, AlertTriangle } from "lucide-react";

interface CameraCaptureProps {
  onCaptureConfirm: (file: File) => void;
  onFallbackFileSelect: (file: File) => void;
}

export const CameraCapture: React.FC<CameraCaptureProps> = ({
  onCaptureConfirm,
  onFallbackFileSelect,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fallbackInputRef = useRef<HTMLInputElement | null>(null);

  const [isOpen, setIsOpen] = useState(false);
  const [facingMode, setFacingMode] = useState<"environment" | "user">("environment");
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [activeDeviceIdx, setActiveDeviceIdx] = useState(0);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [capturedBlob, setCapturedBlob] = useState<Blob | null>(null);
  const [captureDims, setCaptureDims] = useState<{ w: number; h: number } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const stopTracks = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopTracks();
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [stopTracks, previewUrl]);

  const startCamera = useCallback(
    async (mode: "environment" | "user", deviceId?: string) => {
      setErrorMsg(null);
      stopTracks();

      if (!window.isSecureContext && window.location.hostname !== "localhost" && window.location.hostname !== "127.0.0.1") {
        setErrorMsg(
          "Camera access requires HTTPS or localhost. On a mobile device over Wi-Fi, launch Vite with HTTPS (see docs/USER_GUIDE.md) or use the mobile camera file capture fallback below."
        );
        return;
      }

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setErrorMsg(
          "Live MediaDevices camera API is unsupported in this browser. Use the mobile camera / gallery upload fallback."
        );
        return;
      }

      try {
        const videoConstraints: MediaTrackConstraints = deviceId
          ? {
              deviceId: { exact: deviceId },
              width: { ideal: 3840 },
              height: { ideal: 2160 },
            }
          : {
              facingMode: { ideal: mode },
              width: { ideal: 3840 },
              height: { ideal: 2160 },
            };

        // Video only — never request microphone audio
        const stream = await navigator.mediaDevices.getUserMedia({
          video: videoConstraints,
          audio: false,
        });
        streamRef.current = stream;
        setIsOpen(true);

        if (navigator.mediaDevices.enumerateDevices) {
          const allDevs = await navigator.mediaDevices.enumerateDevices();
          setDevices(allDevs.filter((d) => d.kind === "videoinput"));
        }

        requestAnimationFrame(() => {
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
            videoRef.current.play().catch(() => undefined);
          }
        });
      } catch (err: any) {
        const name = err?.name || "";
        if (name === "NotAllowedError" || name === "PermissionDeniedError") {
          setErrorMsg(
            "Camera permission denied. Allow camera access in your browser site settings or use the upload / mobile capture fallback."
          );
        } else if (name === "NotFoundError" || name === "DevicesNotFoundError") {
          setErrorMsg("No camera hardware detected on this device. Use image upload instead.");
        } else if (name === "NotReadableError" || name === "TrackStartError") {
          setErrorMsg("Camera is already in use by another application. Close the other app and retry.");
        } else {
          setErrorMsg(`Camera initialization error: ${err?.message || "Unknown error"}`);
        }
      }
    },
    [stopTracks]
  );

  const handleOpenCamera = () => {
    setPreviewUrl(null);
    setCapturedBlob(null);
    startCamera(facingMode);
  };

  const handleCloseCamera = () => {
    stopTracks();
    setIsOpen(false);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setCapturedBlob(null);
  };

  const handleSwitchCamera = () => {
    if (devices.length > 1) {
      const nextIdx = (activeDeviceIdx + 1) % devices.length;
      setActiveDeviceIdx(nextIdx);
      startCamera(facingMode, devices[nextIdx].deviceId);
    } else {
      const nextMode = facingMode === "environment" ? "user" : "environment";
      setFacingMode(nextMode);
      startCamera(nextMode);
    }
  };

  const handleCapture = () => {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0 || video.videoHeight === 0) {
      setErrorMsg("Camera stream is not ready yet. Wait a moment and retry.");
      return;
    }

    const canvas = document.createElement("canvas");
    // Capture at full native sensor stream resolution (no downscaling)
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    // Lossless PNG preserves hairline crack edges without JPEG compression artifacts
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        setCapturedBlob(blob);
        setCaptureDims({ w: canvas.width, h: canvas.height });
        setPreviewUrl(URL.createObjectURL(blob));
        stopTracks();
      },
      "image/png"
    );
  };

  const handleRetake = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setCapturedBlob(null);
    startCamera(facingMode);
  };

  const handleConfirm = () => {
    if (!capturedBlob) return;
    const fname = `camera_capture_${new Date().toISOString().replace(/[:.]/g, "-")}.png`;
    const file = new File([capturedBlob], fname, { type: "image/png" });
    handleCloseCamera();
    onCaptureConfirm(file);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        {!isOpen && !previewUrl && (
          <button
            type="button"
            onClick={handleOpenCamera}
            className="btn-primary px-4 py-2.5 text-sm flex items-center gap-2 w-full sm:w-auto justify-center"
          >
            <Camera className="w-4 h-4" />
            <span>Open Camera</span>
          </button>
        )}

        <button
          type="button"
          onClick={() => fallbackInputRef.current?.click()}
          className="btn-secondary px-4 py-2.5 text-sm flex items-center gap-2 w-full sm:w-auto justify-center"
        >
          <Upload className="w-4 h-4" />
          <span>Device Camera File / Gallery</span>
        </button>
        <input
          ref={fallbackInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onFallbackFileSelect(f);
            e.target.value = "";
          }}
        />
      </div>

      {errorMsg && (
        <div className="p-3 rounded border border-[#E8D0A7] bg-[#FBF4E8] text-[#926116] text-xs flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isOpen && !previewUrl && (
        <div className="eng-card overflow-hidden">
          <div className="relative bg-black flex items-center justify-center max-h-[65vh]">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="w-full max-h-[65vh] object-contain"
            />
            {/* Framing guide overlay */}
            <div className="pointer-events-none absolute inset-4 border border-dashed border-white/60 rounded flex flex-col justify-between p-2">
              <div className="flex justify-between text-[11px] text-white bg-black/55 px-2 py-1 rounded">
                <span>Hold perpendicular to concrete surface • Avoid shadows & motion</span>
                <span>Include 50 mm / 20 mm ArUco or QR marker coplanar with crack</span>
              </div>
              <div className="self-end text-[10px] text-white/90 bg-black/55 px-2 py-0.5 rounded border border-white/30">
                Reference Marker Zone
              </div>
            </div>
          </div>

          <div className="p-3 bg-white border-t border-[#DCE1E7] flex flex-wrap items-center justify-between gap-2">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={handleSwitchCamera}
                className="btn-secondary px-3 py-2 text-xs flex items-center gap-1.5"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Switch Camera</span>
              </button>
              <button
                type="button"
                onClick={handleCloseCamera}
                className="btn-secondary px-3 py-2 text-xs flex items-center gap-1.5"
              >
                <X className="w-3.5 h-3.5" />
                <span>Close Camera</span>
              </button>
            </div>
            <button
              type="button"
              onClick={handleCapture}
              className="btn-primary px-5 py-2.5 text-sm flex items-center gap-2 w-full sm:w-auto justify-center"
            >
              <Camera className="w-4 h-4" />
              <span>Capture Photo</span>
            </button>
          </div>
        </div>
      )}

      {previewUrl && (
        <div className="eng-card overflow-hidden">
          <div className="bg-slate-900 flex justify-center max-h-[60vh]">
            <img src={previewUrl} alt="Captured inspection still" className="max-h-[60vh] object-contain" />
          </div>
          <div className="p-3 bg-white border-t border-[#DCE1E7] flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs text-[#64748B]">
              Captured full-resolution frame: {captureDims?.w} × {captureDims?.h} px (lossless PNG)
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={handleRetake}
                className="btn-secondary px-3 py-2 text-xs flex items-center gap-1.5"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Retake Photo</span>
              </button>
              <button
                type="button"
                onClick={handleConfirm}
                className="btn-primary px-4 py-2 text-xs flex items-center gap-1.5"
              >
                <Check className="w-3.5 h-3.5" />
                <span>Confirm Photo</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
