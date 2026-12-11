import React from "react";
import { PriorityLevel } from "../types";

const STYLES: Record<string, { bg: string; text: string; border: string }> = {
  Low: { bg: "#EAF4EE", text: "#36754B", border: "#BBD9C6" },
  Moderate: { bg: "#FBF4E8", text: "#B7812D", border: "#E8D0A7" },
  High: { bg: "#FBECEC", text: "#B83A3A", border: "#E8B7B7" },
  "Review required": { bg: "#FBF4E8", text: "#926116", border: "#E8D0A7" },
  Unclassified: { bg: "#F1F5F9", text: "#64748B", border: "#DCE1E7" },
};

export const PriorityBadge: React.FC<{ priority?: PriorityLevel | string }> = ({ priority = "Unclassified" }) => {
  const s = STYLES[priority] || STYLES.Unclassified;
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 text-xs font-semibold rounded border whitespace-nowrap"
      style={{ backgroundColor: s.bg, color: s.text, borderColor: s.border }}
    >
      {priority}
    </span>
  );
};
