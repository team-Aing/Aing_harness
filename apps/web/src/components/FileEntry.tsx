"use client";

import { useState } from "react";
import type { Choice, PreviewResponse } from "@/lib/types";
import { DiffView } from "./DiffView";
import styles from "./FileEntry.module.css";

const CHOICES: [Choice, string][] = [
  ["keep", "내 파일 유지"],
  ["replace", "하네스 파일로 바꾸기"],
];

// Skips the two header lines, which also start with + and -.
function count(diff: string, sign: "+" | "-"): number {
  return diff
    .split("\n")
    .slice(2)
    .filter((line) => line.startsWith(sign)).length;
}

export function FileEntry({
  file,
  choice,
  locked,
  onChoose,
}: {
  file: PreviewResponse["files"][number];
  choice?: Choice;
  locked: boolean;
  onChoose: (choice: Choice) => void;
}) {
  const added = count(file.diff, "+");
  const removed = count(file.diff, "-");
  const [open, setOpen] = useState(false);
  const choosable = file.status === "conflict" || file.status === "kept" || choice !== undefined;

  return (
    <div className={styles.file}>
      <details onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary>
          <code>{file.path}</code>
          {added > 0 && <span className={styles.added}> +{added}</span>}
          {removed > 0 && <span className={styles.removed}> −{removed}</span>}
        </summary>
        {open &&
          (file.diff ? (
            <DiffView diff={file.diff} />
          ) : (
            <p className="muted">보여줄 차이가 없어요.</p>
          ))}
      </details>
      {choosable && (
        <fieldset className="row" disabled={locked}>
          <legend className="muted">{file.path} 처리 방법</legend>
          {CHOICES.map(([value, label]) => (
            <label key={value} className="check">
              <input
                type="radio"
                name={`choice:${file.path}`}
                checked={choice === value}
                onChange={() => onChoose(value)}
              />
              {label}
            </label>
          ))}
        </fieldset>
      )}
    </div>
  );
}
