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
  const [open, setOpen] = useState(file.status === "conflict");
  const selected = choice ?? (file.status === "kept" ? "keep" : undefined);
  const choosable = file.status === "conflict" || file.status === "kept" || choice !== undefined;

  return (
    <div className={styles.file}>
      <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary>
          <code>{file.path}</code>
          <span className={styles.counts}>
            {added > 0 && <span className={styles.added}>+{added}</span>}
            {removed > 0 && <span className={styles.removed}>−{removed}</span>}
          </span>
        </summary>
        {open &&
          (file.diff ? (
            <DiffView diff={file.diff} />
          ) : (
            <p className={styles.unreadable}>
              {file.status === "unchanged"
                ? "바뀌는 내용이 없어요."
                : "글자로 차이를 보여줄 수 없는 파일이에요. 저장소에서 직접 확인해 주세요."}
            </p>
          ))}
      </details>
      {choosable && (
        <fieldset className={styles.choices} disabled={locked}>
          <legend>이미 있는 파일이에요. 어떻게 할까요?</legend>
          {CHOICES.map(([value, label]) => (
            <label key={value} className={styles.choice}>
              <input
                type="radio"
                name={`choice:${file.path}`}
                checked={selected === value}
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
