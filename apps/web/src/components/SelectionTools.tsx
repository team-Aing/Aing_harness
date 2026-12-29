"use client";

import { useState } from "react";
import { loadPresets, storePresets, type CustomPreset } from "@/lib/customPresets";
import { PLATFORM_LABEL } from "@/lib/labels";
import {
  applyPreset,
  PLATFORMS,
  selectMatching,
  type Recommendations,
  type Selection,
} from "@/lib/selection";
import type { CatalogItem, Platform, Preset } from "@/lib/types";
import { CustomPresets } from "./CustomPresets";
import styles from "./SelectionTools.module.css";

export function SelectionTools({
  items,
  visible,
  presets,
  recs,
  platforms,
  onPlatforms,
  selection,
  onSelection,
}: {
  items: CatalogItem[];
  visible: CatalogItem[];
  presets: Preset[];
  recs: Recommendations;
  platforms: Platform[];
  onPlatforms: (platforms: Platform[]) => void;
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
    <div className={styles.tools}>
      <fieldset>
        <legend>사용하는 도구</legend>
        <div className="row">
          {PLATFORMS.map((platform) => (
            <label key={platform} className="check">
              <input
                type="checkbox"
                checked={platforms.includes(platform)}
                // At least one platform stays chosen.
                disabled={platforms.length === 1 && platforms[0] === platform}
                onChange={(e) =>
                  onPlatforms(
                    PLATFORMS.filter((p) =>
                      p === platform ? e.target.checked : platforms.includes(p),
                    ),
                  )
                }
              />
              {PLATFORM_LABEL[platform]}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend>한 번에 고르기</legend>
        <div className={styles.stack}>
          <button
            type="button"
            className="button"
            onClick={() => onSelection(selectMatching(visible, recs, false))}
          >
            맞는 항목 모두
          </button>
          <button
            type="button"
            className="button"
            onClick={() => onSelection(selectMatching(visible, recs, true))}
          >
            확실한 항목만
          </button>
          <button type="button" className="button" onClick={() => onSelection({})}>
            모두 해제
          </button>
        </div>
      </fieldset>
      {presets.length > 0 && (
        <fieldset>
          <legend>프리셋 더하기</legend>
          <div className={styles.stack}>
            {presets.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className="button"
                title={preset.description}
                onClick={() => apply(preset.name, preset.items)}
              >
                {preset.name}
              </button>
            ))}
          </div>
        </fieldset>
      )}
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
      <p className="muted" role="status">
        {message}
      </p>
    </div>
  );
}
