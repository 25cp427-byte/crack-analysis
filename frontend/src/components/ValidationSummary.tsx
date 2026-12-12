import React from "react";

export function bestSnapshot(models: Record<string, any> = {}) {
  return Object.values(models).filter(m => m.available && m.validation)
    .sort((a, b) => b.validation.iou - a.validation.iou)[0];
}

export const ValidationSummary: React.FC<{ model: any }> = ({ model }) => {
  const stats = model?.validation;
  if (!stats) return null;
  return (
    <div className="rounded border border-teal-200 bg-teal-50 p-3 text-xs text-teal-950 space-y-2">
      <strong>Prototype feasibility · Best validation IoU through epoch {stats.through_epoch}</strong>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {["iou", "dice", "precision", "recall"].map((key, i) => (
          <div key={key}>
            {["IoU", "Dice", "Precision", "Recall"][i]}
            <div className="font-semibold text-sm">{(100 * stats[key]).toFixed(2)}%</div>
          </div>
        ))}
      </div>
      <p>Epoch {stats.epoch} · {stats.n} synthetic validation images · Threshold {stats.threshold.toFixed(2)}</p>
      {stats.evaluation && (
        <p>Held-out synthetic test · {stats.evaluation.n} images · IoU {(100 * stats.evaluation.iou).toFixed(2)}% · Dice {(100 * stats.evaluation.dice).toFixed(2)}%</p>
      )}
      <p>For visual review only. Field accuracy and crack width measurements remain unverified.</p>
    </div>
  );
};
