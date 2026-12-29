import { useId } from "react";
import { requirementLabel, sectionName } from "@/lib/labels";
import { isSelected, type Recommendations, type Selection } from "@/lib/selection";
import type { CatalogItem, Unit } from "@/lib/types";
import { EvidenceList } from "./EvidenceList";
import { ItemRow } from "./ItemRow";
import styles from "./DirectorySection.module.css";

export function DirectorySection({
  section,
  unit,
  items,
  recs,
  selection,
  onToggle,
  onSelectAll,
  onClear,
}: {
  section: string;
  unit?: Unit;
  items: CatalogItem[];
  recs: Recommendations;
  selection: Selection;
  onToggle: (id: string, on: boolean) => void;
  onSelectAll: () => void;
  onClear: () => void;
}) {
  const headingId = useId();
  // The strap runs from the heading down to the last selected item.
  const last = items.findLastIndex((item) => isSelected(selection, item.id, section));
  const name = sectionName(section);
  const found = unit ? [...unit.stacks, ...unit.tools, ...unit.signals] : [];

  return (
    <section className={styles.section} aria-labelledby={headingId}>
      <div className={styles.head}>
        <span className={styles.strap} data-on={last >= 0} />
        <div className={styles.title}>
          <h2 id={headingId} className={section && section !== "." ? "mono" : undefined}>
            {name}
          </h2>
          {items.length > 0 && (
            <div className="row">
              <button
                type="button"
                className="link"
                aria-label={`${name} 모두 고르기`}
                onClick={onSelectAll}
              >
                모두 고르기
              </button>
              <button
                type="button"
                className="link"
                aria-label={`${name} 모두 해제`}
                onClick={onClear}
              >
                해제
              </button>
            </div>
          )}
        </div>
        {found.length > 0 && (
          <ul className={styles.found} aria-label="감지한 스택과 도구">
            {found.map((finding) => (
              <li key={finding}>{requirementLabel(finding)}</li>
            ))}
          </ul>
        )}
        {unit && <EvidenceList label="감지 근거 보기" evidence={unit.evidence} />}
      </div>
      {items.length === 0 ? (
        <p className={styles.empty}>여기에 맞는 항목을 찾지 못했어요.</p>
      ) : (
        <ul className={styles.items}>
          {items.map((item, index) => (
            <ItemRow
              key={item.id}
              item={item}
              section={section}
              unit={unit}
              recs={recs}
              selection={selection}
              strap={index < last ? "through" : index === last ? "end" : "off"}
              onToggle={(on) => onToggle(item.id, on)}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
