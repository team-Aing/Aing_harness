"use client";

import { useState } from "react";
import { loadPresets, storePresets, type CustomPreset } from "@/lib/customPresets";
import { applyPreset, type Recommendations, type Selection } from "@/lib/selection";
import type { CatalogItem, Preset } from "@/lib/types";
import { CustomPresets } from "./CustomPresets";
import styles from "./PresetPanel.module.css";

export function PresetPanel({
  items,
  visible,
  presets,
  recs,
  selection,
  onSelection,
}: {
  items: CatalogItem[];
  visible: CatalogItem[];
  presets: Preset[];
  recs: Recommendations;
  selection: Selection;
  onSelection: (selection: Selection) => void;
}) {
  const [message, setMessage] = useState("");
  const [custom, setCustom] = useState<CustomPreset[]>(loadPresets);

  function apply(name: string, ids: string[]) {
    const { selection: next, skipped } = applyPreset(selection, ids, visible, recs);
    onSelection(next);
    const note = skipped.length ? ` 맞지 않는 ${skipped.length}개는 건너뛰었어요.` : "";
    setMessage(`${name} 프리셋을 더했어요.${note}`);
  }

  function update(next: CustomPreset[], done: string) {
    setCustom(next);
    setMessage(storePresets(next) ? done : "이 브라우저에는 프리셋을 저장할 수 없어요.");
  }

  return (
    <section className="panel" aria-labelledby="presets">
      <h2 id="presets">프리셋</h2>
      <p className="muted">자주 함께 쓰는 항목을 한 번에 더해요. 맞지 않는 항목은 건너뛰어요.</p>
      <div className={styles.chips}>
        {presets.map((preset) => (
          <button
            key={preset.id}
            type="button"
            className={styles.preset}
            title={preset.description}
            onClick={() => apply(preset.name, preset.items)}
          >
            {preset.name}
          </button>
        ))}
      </div>
      <p className={styles.message} role="status">
        {message}
      </p>
      <CustomPresets
        presets={custom}
        selectedIds={items.filter((item) => selection[item.id]).map((item) => item.id)}
        onApply={(preset) => apply(preset.name, preset.items)}
        onSave={(preset) =>
          update(
            [...custom.filter((p) => p.name !== preset.name), preset],
            custom.some((p) => p.name === preset.name)
              ? `${preset.name} 프리셋을 새 선택으로 바꿨어요.`
              : `${preset.name} 프리셋을 저장했어요.`,
          )
        }
        onDelete={(name) =>
          update(
            custom.filter((p) => p.name !== name),
            `${name} 프리셋을 지웠어요.`,
          )
        }
      />
    </section>
  );
}
