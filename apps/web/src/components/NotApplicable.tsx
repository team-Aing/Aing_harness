"use client";

import { useState } from "react";
import { KIND_LABEL, requirementLabel, sectionName } from "@/lib/labels";
import { matchSections, REPO_SECTION, type Recommendations, type Selection } from "@/lib/selection";
import type { CatalogItem } from "@/lib/types";
import { KindTile } from "./Icon";
import styles from "./NotApplicable.module.css";

export function NotApplicable({
  items,
  recs,
  selection,
  unitPaths,
  partial,
  onAdd,
}: {
  items: CatalogItem[];
  recs: Recommendations;
  selection: Selection;
  unitPaths: string[];
  partial: boolean;
  onAdd: (id: string, section: string) => void;
}) {
  const rows = items
    .filter((item) => matchSections(item, recs).length === 0)
    .map((item) => ({
      item,
      targets: (item.scope === "repo" ? [REPO_SECTION] : unitPaths).filter(
        (section) => !selection[item.id]?.includes(section),
      ),
    }))
    .filter((row) => row.targets.length > 0);
  if (rows.length === 0) return null;

  return (
    <details className={styles.list}>
      <summary>맞지 않는 항목 {rows.length}개</summary>
      <ul>
        {rows.map(({ item, targets }) => (
          <Row
            key={item.id}
            item={item}
            targets={targets}
            missing={recs.get(item.id)?.missing ?? []}
            partial={partial}
            onAdd={(section) => onAdd(item.id, section)}
          />
        ))}
      </ul>
    </details>
  );
}

function Row({
  item,
  targets,
  missing,
  partial,
  onAdd,
}: {
  item: CatalogItem;
  targets: string[];
  missing: string[];
  partial: boolean;
  onAdd: (section: string) => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const [chosen, setChosen] = useState(targets[0]);
  const target = targets.includes(chosen) ? chosen : targets[0];

  return (
    <li>
      <KindTile kind={item.kind} />
      <div className={styles.body}>
        <p>
          <strong>{item.id}</strong> <span className="muted">{KIND_LABEL[item.kind]}</span>
        </p>
        <p>{item.summary}</p>
        {missing.length > 0 && (
          <p className="muted">
            {partial ? "일부만 확인한 결과에서 찾지 못한 조건: " : "찾지 못한 조건: "}
            {missing.map(requirementLabel).join(", ")}
          </p>
        )}
        {!confirming ? (
          <button type="button" className="button" onClick={() => setConfirming(true)}>
            {item.id} 직접 추가
          </button>
        ) : (
          <div className="row">
            <p role="alert">이 저장소에 맞지 않을 수 있어요. 그래도 추가할지 확인해 주세요.</p>
            {item.scope === "unit" && (
              <label className="row">
                추가할 폴더
                <select value={target} onChange={(e) => setChosen(e.target.value)}>
                  {targets.map((section) => (
                    <option key={section} value={section}>
                      {sectionName(section)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <button
              type="button"
              className="button"
              onClick={() => {
                setConfirming(false);
                onAdd(target);
              }}
            >
              그래도 추가
            </button>
            <button type="button" className="button" onClick={() => setConfirming(false)}>
              취소
            </button>
          </div>
        )}
      </div>
    </li>
  );
}
