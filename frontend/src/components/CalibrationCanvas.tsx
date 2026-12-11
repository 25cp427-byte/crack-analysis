import React, { useEffect, useRef, useState } from "react";
import { ZoomIn, ZoomOut, RotateCcw, Maximize2 } from "lucide-react";

interface CalibrationCanvasProps {
  imageUrl: string;
  mode: "two_point" | "four_point";
  points: number[][];
  onPointsChange: (pts: number[][]) => void;
  referenceSizeMm: number;
}

export const CalibrationCanvas: React.FC<CalibrationCanvasProps> = ({
  imageUrl,
  mode,
  points,
  onPointsChange,
  referenceSizeMm,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);

  const [imgSize, setImgSize] = useState<{ w: number; h: number }>({ w: 0, h: 0 });
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [panMode, setPanMode] = useState(false);
  const panStart = useRef({ x: 0, y: 0, px: 0, py: 0 });

  const maxPts = mode === "two_point" ? 2 : 4;

  const fitToCanvas = (w: number, h: number) => {
    const canvas = canvasRef.current;
    if (!canvas || w === 0 || h === 0) return;
    const s = Math.min(canvas.width / w, canvas.height / h) * 0.95;
    setZoom(s);
    setPan({
      x: (canvas.width - w * s) / 2,
      y: (canvas.height - h * s) / 2,
    });
  };

  useEffect(() => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      imgRef.current = img;
      setImgSize({ w: img.naturalWidth, h: img.naturalHeight });
      fitToCanvas(img.naturalWidth, img.naturalHeight);
    };
    img.src = imageUrl;
  }, [imageUrl]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const img = imgRef.current;
    if (!canvas || !img) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#1E293B";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.save();
    ctx.translate(pan.x, pan.y);
    ctx.scale(zoom, zoom);
    ctx.drawImage(img, 0, 0);

    // Draw lines / polygon
    if (points.length >= 2) {
      ctx.strokeStyle = "#38BDF8";
      ctx.lineWidth = Math.max(2 / zoom, 1.5 / zoom);
      ctx.beginPath();
      ctx.moveTo(points[0][0], points[0][1]);
      for (let i = 1; i < points.length; i++) {
        ctx.lineTo(points[i][0], points[i][1]);
      }
      if (mode === "four_point" && points.length === 4) {
        ctx.closePath();
      }
      ctx.stroke();
    }

    // Draw point markers
    const radius = 6 / zoom;
    points.forEach(([x, y], idx) => {
      ctx.fillStyle = "#F59E0B";
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#FFFFFF";
      ctx.lineWidth = 2 / zoom;
      ctx.stroke();

      ctx.fillStyle = "#FFFFFF";
      ctx.font = `bold ${Math.max(12, Math.round(13 / zoom))}px sans-serif`;
      ctx.fillText(`P${idx + 1}`, x + 8 / zoom, y - 6 / zoom);
    });

    ctx.restore();
  }, [imgSize, zoom, pan, points, mode]);

  const toImageCoords = (clientX: number, clientY: number) => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const cx = ((clientX - rect.left) * canvas.width) / rect.width;
    const cy = ((clientY - rect.top) * canvas.height) / rect.height;
    const ix = (cx - pan.x) / zoom;
    const iy = (cy - pan.y) / zoom;
    if (ix < 0 || iy < 0 || ix > imgSize.w || iy > imgSize.h) return null;
    return [Math.round(ix * 10) / 10, Math.round(iy * 10) / 10];
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    if (panMode || e.button === 1 || e.shiftKey) {
      setIsPanning(true);
      panStart.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y };
      return;
    }
    const pt = toImageCoords(e.clientX, e.clientY);
    if (!pt) return;
    if (points.length >= maxPts) {
      onPointsChange([...points.slice(0, maxPts - 1), pt]);
    } else {
      onPointsChange([...points, pt]);
    }
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!isPanning) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const dx = ((e.clientX - panStart.current.x) * canvas.width) / rect.width;
    const dy = ((e.clientY - panStart.current.y) * canvas.height) / rect.height;
    setPan({ x: panStart.current.px + dx, y: panStart.current.py + dy });
  };

  const pxDistance =
    points.length >= 2
      ? Math.hypot(points[1][0] - points[0][0], points[1][1] - points[0][1])
      : null;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(8, z * 1.25))}
            className="btn-secondary px-2 py-1 flex items-center gap-1"
          >
            <ZoomIn className="w-3.5 h-3.5" /> Zoom In
          </button>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(0.1, z / 1.25))}
            className="btn-secondary px-2 py-1 flex items-center gap-1"
          >
            <ZoomOut className="w-3.5 h-3.5" /> Zoom Out
          </button>
          <button
            type="button"
            onClick={() => fitToCanvas(imgSize.w, imgSize.h)}
            className="btn-secondary px-2 py-1 flex items-center gap-1"
          >
            <Maximize2 className="w-3.5 h-3.5" /> Fit
          </button>
          <button
            type="button"
            onClick={() => setPanMode((p) => !p)}
            className={`px-2 py-1 rounded border ${
              panMode ? "bg-[#315D78] text-white border-[#315D78]" : "btn-secondary"
            }`}
          >
            {panMode ? "Pan Active (Click to Select Points)" : "Pan Tool (or Shift+Drag)"}
          </button>
        </div>
        <button
          type="button"
          onClick={() => onPointsChange([])}
          className="btn-secondary px-2 py-1 flex items-center gap-1"
        >
          <RotateCcw className="w-3.5 h-3.5" /> Reset Points ({points.length}/{maxPts})
        </button>
      </div>

      <canvas
        ref={canvasRef}
        width={900}
        height={520}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={() => setIsPanning(false)}
        onPointerCancel={() => setIsPanning(false)}
        className={`w-full border border-[#DCE1E7] rounded bg-slate-900 touch-none ${
          panMode ? "cursor-grab" : "cursor-crosshair"
        }`}
      />

      <div className="flex flex-wrap items-center justify-between text-xs text-[#64748B]">
        <span>
          {mode === "two_point"
            ? "Click 2 endpoints of a known physical reference length (e.g., ruler or 50 mm target)."
            : "Click 4 corners of a known physical rectangle in order (Top-Left, Top-Right, Bottom-Right, Bottom-Left)."}
        </span>
        {mode === "two_point" && pxDistance !== null && (
          <span className="font-medium text-[#1F2937]">
            Distance: {pxDistance.toFixed(2)} px | Scale:{" "}
            {(referenceSizeMm / pxDistance).toFixed(5)} mm/px
          </span>
        )}
      </div>
    </div>
  );
};
