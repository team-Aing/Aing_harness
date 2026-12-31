"use client";

import { useState } from "react";
import { loadPresets, storePresets, type CustomPreset } from "@/lib/customPresets";
import {
  addMatching,
  hasAllMatching,
  removeItems,
  type Recommendations,
  type Selection,
} from "@/lib/selection";
import type { CatalogItem, Preset } from "@/lib/types";
import styles from "./PresetPanel.module.css";

export function PresetPanel({
  items,
  visible,
  presets,
  recs,
  selection,
  disabled,
  onSelection,
}: {
  items: CatalogItem[];
  visible: CatalogItem[];
  presets: Preset[];
  recs: Recommendations;
  selection: Selection;
  disabled: boolean;
  onSelection: (selection: Selection) => void;
}) {
  const [message, setMessage] = useState("");
  const [custom, setCustom] = useState<CustomPreset[]>(loadPresets);
  // The name being typed, or null while the form is closed.
  const [name, setName] = useState<string | null>(null);

  const selectedIds = items.filter((item) => selection[item.id]).map((item) => item.id);
  const isOn = (preset: CustomPreset) => hasAllMatching(selection, preset.items, visible, recs);

  function toggle(preset: CustomPreset) {
    if (isOn(preset)) {
      const others = [...presets, ...custom].filter((p) => p !== preset && isOn(p));
      const shared = preset.items.filter((id) => others.some((p) => p.items.includes(id)));
      onSelection(
        removeItems(
          selection,
          preset.items.filter((id) => !shared.includes(id)),
        ),
      );
      const kept = shared.some((id) => selection[id]);
      setMessage(kept ? "다른 프리셋에도 있는 항목은 남겨 뒀어요." : "");
      return;
    }
    const { selection: next, skipped } = addMatching(selection, preset.items, visible, recs);
    if (skipped.length === preset.items.length) {
      setMessage(`${preset.name} 프리셋에는 이 저장소에 맞는 항목이 없어요.`);
      return;
    }
    onSelection(next);
    const note = skipped.length ? ` 맞지 않는 ${skipped.length}개는 건너뛰었어요.` : "";
    setMessage(`${preset.name} 프리셋을 더했어요.${note}`);
  }

  function update(next: CustomPreset[], done: string) {
    setCustom(next);
    setMessage(storePresets(next) ? done : "이 브라우저에는 프리셋을 저장할 수 없어요.");
  }

  function save(saved: string) {
    const replaced = custom.some((preset) => preset.name === saved);
    update(
      [...custom.filter((preset) => preset.name !== saved), { name: saved, items: selectedIds }],
      replaced ? `${saved} 프리셋을 새 선택으로 바꿨어요.` : `${saved} 프리셋을 저장했어요.`,
    );
    setName(null);
  }

  const chip = (preset: CustomPreset, title?: string) => (
    <button
      type="button"
      className={styles.preset}
      aria-pressed={isOn(preset)}
      disabled={disabled}
      title={title}
      onClick={() => toggle(preset)}
    >
      {preset.name}
    </button>
  );

  return (
    <section className="panel" aria-labelledby="presets">
      <div className={styles.head}>
        <div>
          <h2 id="presets">프리셋</h2>
          <p className="muted">자주 함께 쓰는 항목을 한 번에 더해요. 한 번 더 누르면 빼요.</p>
        </div>
        <button
          type="button"
          className="button"
          aria-expanded={name !== null}
          disabled={selectedIds.length === 0}
          onClick={() => setName(name === null ? "" : null)}
        >
          지금 선택 저장
        </button>
      </div>
      {name !== null && (
        <form
          className={styles.save}
          onSubmit={(event) => {
            event.preventDefault();
            if (name.trim() && selectedIds.length) save(name.trim());
          }}
        >
          <label>
            프리셋 이름
            <input type="text" autoFocus value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <button
            type="submit"
            className="button"
            disabled={!name.trim() || selectedIds.length === 0}
          >
            저장
          </button>
        </form>
      )}
      <ul className={styles.chips}>
        {presets.map((preset) => (
          <li key={preset.id}>{chip(preset, preset.description)}</li>
        ))}
        {custom.map((preset) => (
          <li key={`custom-${preset.name}`}>
            {chip(preset)}
            <button
              type="button"
              className="link"
              aria-label={`${preset.name} 지우기`}
              onClick={() =>
                update(
                  custom.filter((p) => p !== preset),
                  `${preset.name} 프리셋을 지웠어요.`,
                )
              }
            >
              지우기
            </button>
          </li>
        ))}
      </ul>
      <p className={styles.message} role="status">
        {message}
      </p>
    </section>
  );
}
