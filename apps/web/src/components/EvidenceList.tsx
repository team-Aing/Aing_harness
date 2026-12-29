import { requirementLabel } from "@/lib/labels";
import type { Evidence } from "@/lib/types";

export function EvidenceList({ label, evidence }: { label: string; evidence: Evidence[] }) {
  if (evidence.length === 0) return null;
  return (
    <details className="muted">
      <summary>{label}</summary>
      <ul>
        {evidence.map((entry, index) => (
          <li key={index}>
            {requirementLabel(entry.finding)} <code>{entry.file}</code>{" "}
            {entry.strength === "strong" ? "직접 근거" : "간접 근거"}
          </li>
        ))}
      </ul>
    </details>
  );
}
