import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ZoomIn,
  ZoomOut,
  Maximize,
  Minimize2,
  Brush,
  Eraser,
  Undo2,
  Redo2,
  RotateCcw,
  Ruler,
  Square,
  Hand,
  Save,
} from "lucide-react";
import { CrackMeasurementItem } from "../types";

export type ViewLayerMode =
  | "hairline"
  | "overlay"
  | "mask"
  | "skeleton"
  | "width_heatmap"
  | "branch_vis"
  | "bbox_vis"
  | "original"
  | "side_by_side"
  | "before_after";

interface MaskEditorCanvasProps {
  sourceUrl: string;
  maskUrl: string;
  skeletonUrl: string;
  widthHeatmapUrl: string;
  branchVisUrl: string;
  bboxVisUrl: string;
  hairlineUrl?: string;
  overlayUrl: string;
  imageWidth: number;
  imageHeight: number;
  scaleMmPerPx: number | null;
  selectedCrack: CrackMeasurementItem | null;
  onSaveCorrectedMask: (maskPngBase64: string, roiPolygon: number[][] | null, reference?: { points: number[][]; distance_mm: number }) => Promise<void>;
  saving: boolean;
  readOnly?: boolean;
}

export const MaskEditorCanvas: React.FC<MaskEditorCanvasProps> = ({
  sourceUrl,
  maskUrl,
  skeletonUrl,
  widthHeatmapUrl,
  branchVisUrl,
  bboxVisUrl,
  hairlineUrl,
  overlayUrl,
  imageWidth,
  imageHeight,
  scaleMmPerPx,
  selectedCrack,
  onSaveCorrectedMask,
  saving,
  readOnly = false,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Offscreen full-resolution mask canvas (pixel-exact to imageWidth x imageHeight)
  const maskCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const originalMaskDataRef = useRef<ImageData | null>(null);
  const undoStack = useRef<ImageData[]>([]);
  const redoStack = useRef<ImageData[]>([]);

  const sourceImgRef = useRef<HTMLImageElement | null>(null);
  const auxImgRef = useRef<HTMLImageElement | null>(null);
  const skelImgRef = useRef<HTMLImageElement | null>(null);

  const [viewMode, setViewMode] = useState<ViewLayerMode>("overlay");
  const [showOriginalToggle, setShowOriginalToggle] = useState(true);
  const [showMaskToggle, setShowMaskToggle] = useState(true);
  const [showSkeletonToggle, setShowSkeletonToggle] = useState(false);
  const [overlayOpacity, setOverlayOpacity] = useState(0.6);
  const [sliderPos, setSliderPos] = useState(50);

  const [tool, setTool] = useState<"pan" | "brush" | "eraser" | "ruler" | "roi">("pan");
  const [brushSize, setBrushSize] = useState(8);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [hasEdits, setHasEdits] = useState(false);
  const [undoCount, setUndoCount] = useState(0);
  const [redoCount, setRedoCount] = useState(0);

  const [knownMm, setKnownMm] = useState("");
  const [rulerPts, setRulerPts] = useState<number[][]>([]);
  const [roiRect, setRoiRect] = useState<{ x1: number; y1: number; x2: number; y2: number } | null>(null);

  const [imageError, setImageError] = useState("");
  const [maskReady, setMaskReady] = useState(false);
  const canEdit = !readOnly && !saving && maskReady && ((viewMode === "overlay" && showMaskToggle) || viewMode === "mask");
  const isDrawing = useRef(false);
  const isPanning = useRef(false);
  const lastImgPt = useRef<{ x: number; y: number } | null>(null);
  const panStart = useRef({ x: 0, y: 0, px: 0, py: 0 });
  const roiStart = useRef<{ x: number; y: number } | null>(null);

  const fitScreen = useCallback(() => {
    const c = canvasRef.current;
    if (!c || imageWidth <= 0 || imageHeight <= 0) return;
    const s = Math.min(c.width / imageWidth, c.height / imageHeight) * 0.96;
    setZoom(s);
    setPan({
      x: (c.width - imageWidth * s) / 2,
      y: (c.height - imageHeight * s) / 2,
    });
  }, [imageWidth, imageHeight]);

  // Load images & initialize offscreen mask canvas
  useEffect(() => {
    setMaskReady(false);
    const sImg = new Image();
    sImg.onerror = () => setImageError("Source image unavailable. Reload this inspection.");
    sImg.crossOrigin = "anonymous";
    sImg.onload = () => {
      sourceImgRef.current = sImg;
      fitScreen();
      redraw();
    };
    sImg.src = sourceUrl;

    const mImg = new Image();
    mImg.crossOrigin = "anonymous";
    mImg.onerror = () => setImageError("Mask unavailable. Editing is disabled.");
    mImg.onload = () => {
      const off = document.createElement("canvas");
      off.width = imageWidth || mImg.naturalWidth;
      off.height = imageHeight || mImg.naturalHeight;
      const octx = off.getContext("2d");
      if (octx) {
        octx.drawImage(mImg, 0, 0, off.width, off.height);
        originalMaskDataRef.current = octx.getImageData(0, 0, off.width, off.height);
      }
      maskCanvasRef.current = off;
      setMaskReady(true);
      undoStack.current = [];
      redoStack.current = [];
      setUndoCount(0);
      setRedoCount(0);
      setHasEdits(false);
      redraw();
    };
    mImg.src = maskUrl;

    const skImg = new Image();
    skImg.crossOrigin = "anonymous";
    skImg.onload = () => {
      skelImgRef.current = skImg;
      redraw();
    };
    skImg.onerror = () => setImageError("Skeleton image unavailable.");
    skImg.src = skeletonUrl;
    return () => {
      for (const img of [sImg, mImg, skImg]) img.onload = img.onerror = null;
    };
  }, [sourceUrl, maskUrl, skeletonUrl, imageWidth, imageHeight, fitScreen]);

  // Load auxiliary visualization image when mode changes
  useEffect(() => {
    const urlMap: Record<string, string> = {
      width_heatmap: widthHeatmapUrl,
      branch_vis: branchVisUrl,
      bbox_vis: bboxVisUrl,
      hairline: hairlineUrl ?? "",
      before_after: overlayUrl,
    };
    const targetUrl = urlMap[viewMode];
    if (!targetUrl) {
      auxImgRef.current = null;
      redraw();
      return;
    }
    auxImgRef.current = null;
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      auxImgRef.current = img;
      redraw();
    };
    img.onerror = () => setImageError("Selected visualization unavailable. Try another layer.");
    img.src = targetUrl;
    return () => { img.onload = img.onerror = null; };
  }, [viewMode, widthHeatmapUrl, branchVisUrl, bboxVisUrl, overlayUrl, hairlineUrl]);

  const redraw = useCallback(() => {
    const c = canvasRef.current;
    const sImg = sourceImgRef.current;
    if (!c || !sImg) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, c.width, c.height);
    ctx.fillStyle = "#111827";
    ctx.fillRect(0, 0, c.width, c.height);

    if (viewMode === "before_after" && auxImgRef.current) {
      ctx.save();
      ctx.translate(pan.x, pan.y);
      ctx.scale(zoom, zoom);
      ctx.drawImage(sImg, 0, 0, imageWidth, imageHeight);
      const splitX = (sliderPos / 100) * imageWidth;
      ctx.beginPath();
      ctx.rect(splitX, 0, imageWidth - splitX, imageHeight);
      ctx.clip();
      ctx.drawImage(auxImgRef.current, 0, 0, imageWidth, imageHeight);
      ctx.restore();

      // Draw divider line in viewport space
      const divScreenX = pan.x + splitX * zoom;
      ctx.strokeStyle = "#FFFFFF";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(divScreenX, 0);
      ctx.lineTo(divScreenX, c.height);
      ctx.stroke();
      return;
    }

    ctx.save();
    ctx.translate(pan.x, pan.y);
    ctx.scale(zoom, zoom);

    if (viewMode === "hairline" || viewMode === "width_heatmap" || viewMode === "branch_vis" || viewMode === "bbox_vis") {
      if (auxImgRef.current) {
        ctx.drawImage(auxImgRef.current, 0, 0, imageWidth, imageHeight);
      } else {
        ctx.drawImage(sImg, 0, 0, imageWidth, imageHeight);
      }
    } else if (viewMode === "mask") {
      ctx.fillStyle = "#000000";
      ctx.fillRect(0, 0, imageWidth, imageHeight);
      if (maskCanvasRef.current) {
        ctx.drawImage(maskCanvasRef.current, 0, 0);
      }
    } else {
      // Standard overlay / original / skeleton interactive view
      if (viewMode === "original" || (showOriginalToggle && viewMode === "overlay")) {
        ctx.drawImage(sImg, 0, 0, imageWidth, imageHeight);
      } else {
        ctx.fillStyle = "#1E293B";
        ctx.fillRect(0, 0, imageWidth, imageHeight);
      }

      if (showMaskToggle && viewMode === "overlay" && maskCanvasRef.current) {
        // Convert opaque black/white binary mask into transparent-background crimson overlay
        const mctx = maskCanvasRef.current.getContext("2d");
        if (mctx) {
          const srcData = mctx.getImageData(0, 0, imageWidth, imageHeight);
          const tmp = document.createElement("canvas");
          tmp.width = imageWidth;
          tmp.height = imageHeight;
          const tctx = tmp.getContext("2d");
          if (tctx) {
            const outData = tctx.createImageData(imageWidth, imageHeight);
            const s = srcData.data;
            const d = outData.data;
            for (let i = 0; i < s.length; i += 4) {
              if (s[i] > 127) {
                d[i] = 220;
                d[i + 1] = 38;
                d[i + 2] = 38;
                d[i + 3] = 255;
              } else {
                d[i + 3] = 0;
              }
            }
            tctx.putImageData(outData, 0, 0);
            ctx.save();
            ctx.globalAlpha = overlayOpacity;
            ctx.drawImage(tmp, 0, 0);
            ctx.restore();
          }
        }
      }

      if (((viewMode === "overlay" && showSkeletonToggle) || viewMode === "skeleton") && skelImgRef.current) {
        ctx.save();
        ctx.globalAlpha = 0.9;
        ctx.globalCompositeOperation = "screen";
        ctx.drawImage(skelImgRef.current, 0, 0, imageWidth, imageHeight);
        ctx.restore();
      }
    }

    // Highlight selected crack bbox
    if (selectedCrack && selectedCrack.bbox?.length === 4) {
      const [bx, by, bw, bh] = selectedCrack.bbox;
      ctx.strokeStyle = "#FBBF24";
      ctx.lineWidth = Math.max(2 / zoom, 2);
      ctx.strokeRect(bx - 4, by - 4, bw + 8, bh + 8);
      ctx.fillStyle = "#FBBF24";
      ctx.font = `bold ${Math.max(12, Math.round(14 / zoom))}px sans-serif`;
      ctx.fillText(selectedCrack.crack_label, bx, Math.max(14 / zoom, by - 8));
    }

    // Draw ROI rectangle
    if (roiRect) {
      const x = Math.min(roiRect.x1, roiRect.x2);
      const y = Math.min(roiRect.y1, roiRect.y2);
      const w = Math.abs(roiRect.x2 - roiRect.x1);
      const h = Math.abs(roiRect.y2 - roiRect.y1);
      ctx.strokeStyle = "#38BDF8";
      ctx.lineWidth = 2 / zoom;
      ctx.setLineDash([6 / zoom, 4 / zoom]);
      ctx.strokeRect(x, y, w, h);
      ctx.setLineDash([]);
    }

    // Draw manual 2-point ruler
    if (rulerPts.length > 0) {
      ctx.fillStyle = "#22C55E";
      rulerPts.forEach(([rx, ry]) => {
        ctx.beginPath();
        ctx.arc(rx, ry, 5 / zoom, 0, Math.PI * 2);
        ctx.fill();
      });
      if (rulerPts.length === 2) {
        ctx.strokeStyle = "#22C55E";
        ctx.lineWidth = 2.5 / zoom;
        ctx.beginPath();
        ctx.moveTo(rulerPts[0][0], rulerPts[0][1]);
        ctx.lineTo(rulerPts[1][0], rulerPts[1][1]);
        ctx.stroke();
      }
    }

    ctx.restore();
  }, [
    viewMode,
    showOriginalToggle,
    showMaskToggle,
    showSkeletonToggle,
    overlayOpacity,
    sliderPos,
    zoom,
    pan,
    imageWidth,
    imageHeight,
    selectedCrack,
    roiRect,
    rulerPts,
  ]);

  useEffect(() => {
    redraw();
  }, [redraw]);

  const toImageCoords = (clientX: number, clientY: number) => {
    const c = canvasRef.current;
    if (!c) return { x: 0, y: 0 };
    const rect = c.getBoundingClientRect();
    const cx = ((clientX - rect.left) * c.width) / rect.width;
    const cy = ((clientY - rect.top) * c.height) / rect.height;
    return {
      x: (cx - pan.x) / zoom,
      y: (cy - pan.y) / zoom,
    };
  };

  const pushUndoSnapshot = () => {
    const off = maskCanvasRef.current;
    if (!off) return;
    const octx = off.getContext("2d");
    if (!octx) return;
    undoStack.current.push(octx.getImageData(0, 0, off.width, off.height));
    if (undoStack.current.length > 25) undoStack.current.shift();
    redoStack.current = [];
    setUndoCount(undoStack.current.length);
    setRedoCount(0);
  };

  const paintStroke = (from: { x: number; y: number }, to: { x: number; y: number }, erase: boolean) => {
    const off = maskCanvasRef.current;
    if (!off) return;
    const octx = off.getContext("2d");
    if (!octx) return;
    octx.save();
    octx.strokeStyle = erase ? "#000000" : "#FFFFFF";
    octx.fillStyle = erase ? "#000000" : "#FFFFFF";
    octx.lineWidth = brushSize;
    octx.lineCap = "round";
    octx.lineJoin = "round";
    octx.beginPath();
    octx.moveTo(from.x, from.y);
    octx.lineTo(to.x, to.y);
    octx.stroke();
    octx.beginPath();
    octx.arc(to.x, to.y, brushSize / 2, 0, Math.PI * 2);
    octx.fill();
    octx.restore();
    setHasEdits(true);
    redraw();
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    if (tool === "pan" || e.button === 1 || e.shiftKey) {
      isPanning.current = true;
      panStart.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y };
      return;
    }

    const pt = toImageCoords(e.clientX, e.clientY);
    if (tool === "ruler") {
      setRulerPts((prev) => (prev.length >= 2 ? [[pt.x, pt.y]] : [...prev, [pt.x, pt.y]]));
      return;
    }
    if (!canEdit) return;
    if (tool === "roi") {
      roiStart.current = pt;
      setRoiRect({ x1: pt.x, y1: pt.y, x2: pt.x, y2: pt.y });
      return;
    }
    if (tool === "brush" || tool === "eraser") {
      pushUndoSnapshot();
      isDrawing.current = true;
      lastImgPt.current = pt;
      paintStroke(pt, pt, tool === "eraser");
    }
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (isPanning.current) {
      const c = canvasRef.current;
      if (!c) return;
      const rect = c.getBoundingClientRect();
      const dx = ((e.clientX - panStart.current.x) * c.width) / rect.width;
      const dy = ((e.clientY - panStart.current.y) * c.height) / rect.height;
      setPan({ x: panStart.current.px + dx, y: panStart.current.py + dy });
      return;
    }
    if (!canEdit) return;
    if (tool === "roi" && roiStart.current) {
      const pt = toImageCoords(e.clientX, e.clientY);
      setRoiRect({ x1: roiStart.current.x, y1: roiStart.current.y, x2: pt.x, y2: pt.y });
      return;
    }
    if (isDrawing.current && lastImgPt.current && (tool === "brush" || tool === "eraser")) {
      const pt = toImageCoords(e.clientX, e.clientY);
      paintStroke(lastImgPt.current, pt, tool === "eraser");
      lastImgPt.current = pt;
    }
  };

  const handlePointerUp = () => {
    isPanning.current = false;
    isDrawing.current = false;
    lastImgPt.current = null;
    roiStart.current = null;
  };

  const handleUndo = () => {
    const off = maskCanvasRef.current;
    if (!off || undoStack.current.length === 0) return;
    const octx = off.getContext("2d");
    if (!octx) return;
    redoStack.current.push(octx.getImageData(0, 0, off.width, off.height));
    const prev = undoStack.current.pop()!;
    octx.putImageData(prev, 0, 0);
    setHasEdits(true);
    setUndoCount(undoStack.current.length);
    setRedoCount(redoStack.current.length);
    redraw();
  };

  const handleRedo = () => {
    const off = maskCanvasRef.current;
    if (!off || redoStack.current.length === 0) return;
    const octx = off.getContext("2d");
    if (!octx) return;
    undoStack.current.push(octx.getImageData(0, 0, off.width, off.height));
    const nxt = redoStack.current.pop()!;
    octx.putImageData(nxt, 0, 0);
    setHasEdits(true);
    setUndoCount(undoStack.current.length);
    setRedoCount(redoStack.current.length);
    redraw();
  };

  const handleResetMask = () => {
    const off = maskCanvasRef.current;
    if (!off || !originalMaskDataRef.current) return;
    pushUndoSnapshot();
    const octx = off.getContext("2d");
    if (!octx) return;
    octx.putImageData(originalMaskDataRef.current, 0, 0);
    setRoiRect(null);
    setHasEdits(false);
    redraw();
  };

  const handleSave = async (calibrate = false) => {
    const off = maskCanvasRef.current;
    if (!off) return;
    const dataUrl = off.toDataURL("image/png");
    let roiPoly: number[][] | null = null;
    if (roiRect && Math.abs(roiRect.x2 - roiRect.x1) > 10 && Math.abs(roiRect.y2 - roiRect.y1) > 10) {
      const x1 = Math.max(0, Math.min(roiRect.x1, roiRect.x2));
      const y1 = Math.max(0, Math.min(roiRect.y1, roiRect.y2));
      const x2 = Math.min(imageWidth, Math.max(roiRect.x1, roiRect.x2));
      const y2 = Math.min(imageHeight, Math.max(roiRect.y1, roiRect.y2));
      roiPoly = [
        [x1, y1],
        [x2, y1],
        [x2, y2],
        [x1, y2],
      ];
    }
    if (roiRect && !roiPoly) {
      setImageError("Draw a region wider and taller than 10 pixels, or reset the selection.");
      return;
    }
    await onSaveCorrectedMask(dataUrl, roiPoly, calibrate ? { points: rulerPts, distance_mm: Number(knownMm) } : undefined);
  };

  useEffect(() => {
    const sync = () => setIsFullscreen(document.fullscreenElement === containerRef.current);
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, []);

  const toggleFullscreen = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await containerRef.current?.requestFullscreen();
    } catch {
      setImageError("Fullscreen is unavailable in this browser.");
    }
  };

  const rulerDistPx =
    rulerPts.length === 2
      ? Math.hypot(rulerPts[1][0] - rulerPts[0][0], rulerPts[1][1] - rulerPts[0][1])
      : null;

  return (
    <div ref={containerRef} className="eng-card p-3 space-y-3 bg-white overflow-auto">
      {imageError && <div role="alert" className="text-red-800 text-xs">{imageError} <button type="button" onClick={() => setImageError("")}>Dismiss</button></div>}
      {hairlineUrl && (
        <p className="text-xs leading-relaxed rounded border border-amber-300 bg-amber-50 p-3 text-amber-950">
          Open Hairline Review to compare the red measured mask with amber candidates.
          Amber can include paint edges or texture. Check Original, then use Overlay to trace verified cracks manually.
          Unconfirmed candidates are excluded from measurements and reports.
        </p>
      )}
      {/* View Mode Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCE1E7] pb-2.5">
        <div className="flex flex-wrap gap-1">
          {(
            [
              ["overlay", "Overlay"],
              ["hairline", "Hairline Review"],
              ["mask", "Binary Mask"],
              ["skeleton", "Skeleton"],
              ["width_heatmap", "Width Heatmap"],
              ["branch_vis", "Branching"],
              ["bbox_vis", "Bounding Boxes"],
              ["original", "Original"],
              ["side_by_side", "Side-by-Side"],
              ["before_after", "Before/After Slider"],
            ] as Array<[ViewLayerMode, string]>
          ).filter(([id]) => id !== "hairline" || hairlineUrl).map(([id, lbl]) => (
            <button
              key={id}
              type="button"
              onClick={() => { setViewMode(id); setTool("pan"); }}
              className={`px-2.5 py-1 text-xs rounded border ${
                viewMode === id
                  ? "bg-[#203647] text-white border-[#203647]"
                  : "bg-white text-[#1F2937] border-[#DCE1E7] hover:bg-slate-50"
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5 text-xs">
          {viewMode !== "side_by_side" && <>
          <button type="button" onClick={() => setZoom((z) => Math.min(10, z * 1.25))} className="btn-secondary p-1.5" title="Zoom In">
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button type="button" onClick={() => setZoom((z) => Math.max(0.1, z / 1.25))} className="btn-secondary p-1.5" title="Zoom Out">
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button type="button" onClick={fitScreen} className="btn-secondary px-2 py-1 text-xs">
            Fit
          </button>
          </>}
          <button type="button" onClick={toggleFullscreen} className="btn-secondary p-1.5" title="Fullscreen">
            {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {viewMode !== "side_by_side" && <>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        {viewMode === "overlay" && <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showOriginalToggle} onChange={(e) => setShowOriginalToggle(e.target.checked)} />
            <span>Original</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showMaskToggle} onChange={(e) => { setShowMaskToggle(e.target.checked); setTool("pan"); }} />
            <span>Mask</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showSkeletonToggle} onChange={(e) => setShowSkeletonToggle(e.target.checked)} />
            <span>Skeleton</span>
          </label>
          <label className="flex items-center gap-1.5">
            <span>Opacity: {Math.round(overlayOpacity * 100)}%</span>
            <input
              type="range"
              min={0.1}
              max={1}
              step={0.05}
              value={overlayOpacity}
              onChange={(e) => setOverlayOpacity(Number(e.target.value))}
              className="w-20"
            />
          </label>
        </div>}

        {/* Interactive tools */}
        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              ["pan", "Pan", Hand],
              ["brush", "Brush (+)", Brush],
              ["eraser", "Eraser (-)", Eraser],
              ["ruler", "2-Pt Measure", Ruler],
              ["roi", "ROI Box", Square],
            ] as const
          ).filter(([id]) => id === "pan" || (id === "ruler" ? viewMode !== "before_after" : canEdit)).map(([tid, label, Icon]) => (
            <button
              key={tid}
              type="button"
              onClick={() => setTool(tid)}
              className={`px-2 py-1 rounded border flex items-center gap-1 ${
                tool === tid ? "bg-[#315D78] text-white border-[#315D78]" : "btn-secondary"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </button>
          ))}

          {canEdit && (tool === "brush" || tool === "eraser") && (
            <label className="flex items-center gap-1 px-2">
              <span>Size {brushSize}px</span>
              <input
                type="range"
                min={2}
                max={40}
                value={brushSize}
                onChange={(e) => setBrushSize(Number(e.target.value))}
                className="w-16"
              />
            </label>
          )}

          {canEdit && <>
          <button type="button" onClick={handleUndo} disabled={undoCount === 0} className="btn-secondary p-1.5 disabled:opacity-40" title="Undo">
            <Undo2 className="w-3.5 h-3.5" />
          </button>
          <button type="button" onClick={handleRedo} disabled={redoCount === 0} className="btn-secondary p-1.5 disabled:opacity-40" title="Redo">
            <Redo2 className="w-3.5 h-3.5" />
          </button>
          <button type="button" onClick={handleResetMask} className="btn-secondary px-2 py-1 flex items-center gap-1" title="Reset Mask">
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
          <button
            type="button"
            disabled={saving || (!hasEdits && !roiRect)}
            onClick={() => handleSave()}
            className="btn-primary px-3 py-1 flex items-center gap-1.5"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "Recalculating..." : hasEdits || roiRect ? "Recalculate Measurements" : "Save & Recalculate"}</span>
          </button>
          </>}
        </div>
      </div>
      </>}

      {!scaleMmPerPx && !readOnly && tool === "ruler" && (
        <div className="flex flex-wrap items-center gap-3 rounded bg-sky-50 p-3 text-sm">
          <span>Mark two endpoints of a known length on the wall ({rulerPts.length}/2).</span>
          <label>Reference length (mm)
            <input type="number" min="0" step="any" className="eng-input" value={knownMm}
              onChange={e => setKnownMm(e.target.value)} />
          </label>
          <button type="button" className="btn-primary" onClick={() => handleSave(true)}
            disabled={!maskReady || saving || !rulerDistPx || rulerDistPx < 2 || !(Number(knownMm) > 0)}>
            Save mask and calculate in mm
          </button>
        </div>
      )}
      {viewMode === "before_after" && (
        <div className="flex items-center gap-3 text-xs text-[#64748B]">
          <span>Before (Original)</span>
          <input
            type="range"
            min={0}
            max={100}
            value={sliderPos}
            onChange={(e) => setSliderPos(Number(e.target.value))}
            className="flex-1"
          />
          <span>After (Segmentation Overlay)</span>
        </div>
      )}

      {viewMode === "side_by_side" ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="border border-[#DCE1E7] rounded overflow-hidden bg-slate-900">
            <div className="bg-slate-800 text-white text-xs px-3 py-1.5">Original / Source Photo</div>
            <img src={sourceUrl} alt="Original" className="w-full max-h-[500px] object-contain mx-auto" />
          </div>
          <div className="border border-[#DCE1E7] rounded overflow-hidden bg-slate-900">
            <div className="bg-slate-800 text-white text-xs px-3 py-1.5">Segmentation Overlay</div>
            <img src={overlayUrl} alt="Overlay" className="w-full max-h-[500px] object-contain mx-auto" />
          </div>
        </div>
      ) : (
        <canvas
          ref={canvasRef}
          width={1080}
          height={580}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
          className={`w-full border border-[#DCE1E7] rounded bg-slate-900 touch-none ${
            tool === "pan" ? "cursor-grab" : "cursor-crosshair"
          }`}
        />
      )}

      {viewMode !== "side_by_side" && <>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#64748B]">
        <div>
          Image dimensions: {imageWidth} × {imageHeight} px | Zoom: {Math.round(zoom * 100)}%
          {roiRect && " | ROI box selected (click Recalculate Measurements to apply)"}
        </div>
        {rulerDistPx !== null && (
          <div className="font-medium text-[#1F2937]">
            Manual 2-Point Distance:
            {scaleMmPerPx ? ` (${(rulerDistPx * scaleMmPerPx).toFixed(2)} mm)` : "Scale required"}
          </div>
        )}
      </div>
      </>}
    </div>
  );
};
