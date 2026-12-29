import { requirementLabel } from "@/lib/labels";
import type { Evidence } from "@/lib/types";
import styles from "./DirectorySection.module.css";

export function EvidenceList({ label, evidence }: { label: string; evidence: Evidence[] }) {
  if (evidence.length === 0) return null;
  return (
    <details className={styles.evidence}>
      <summary>{label}</summary>
      <ul>
        {evidence.map((entry, index) => (
          <li key={index}>
            <strong>{requirementLabel(entry.finding)}</strong> <code>{entry.file}</code>{" "}
            <span>{entry.strength === "strong" ? "직접 근거" : "간접 근거"}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
