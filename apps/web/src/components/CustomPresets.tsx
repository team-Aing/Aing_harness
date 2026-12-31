"use client";

import { useState } from "react";
import type { CustomPreset } from "@/lib/customPresets";
import styles from "./SelectionTools.module.css";

export function CustomPresets({
  presets,
  selectedIds,
  onApply,
  onSave,
  onDelete,
}: {
  presets: CustomPreset[];
  selectedIds: string[];
  onApply: (preset: CustomPreset) => void;
  onSave: (preset: CustomPreset) => void;
  onDelete: (name: string) => void;
}) {
  const [name, setName] = useState("");

  return (
    <details className={styles.custom}>
      <summary>내 프리셋 {presets.length}개</summary>
      {presets.map((preset) => (
        <div key={preset.name} className={styles.saved}>
          <span>{preset.name}</span>
          <button type="button" className="link" onClick={() => onApply(preset)}>
            더하기
          </button>
          <button type="button" className="link" onClick={() => onDelete(preset.name)}>
            지우기
          </button>
        </div>
      ))}
      <form
        className={styles.save}
        onSubmit={(event) => {
          event.preventDefault();
          if (!name.trim() || !selectedIds.length) return;
          onSave({ name: name.trim(), items: selectedIds });
          setName("");
        }}
      >
        <label>
          프리셋 이름
          <input type="text" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <button type="submit" className="button" disabled={!name.trim() || !selectedIds.length}>
          지금 선택 저장
        </button>
      </form>
    </details>
  );
}
