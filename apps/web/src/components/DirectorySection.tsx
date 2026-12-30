import { useId } from "react";
import { requirementLabel, sectionName } from "@/lib/labels";
import type { Recommendations, Selection } from "@/lib/selection";
import type { CatalogItem, Unit } from "@/lib/types";
import { EvidenceList } from "./EvidenceList";
import { Icon } from "./Icon";
import { ItemCard } from "./ItemCard";
import styles from "./DirectorySection.module.css";

export function Findings({ unit }: { unit: Unit }) {
  const found = [...unit.stacks, ...unit.tools, ...unit.signals];
  if (found.length === 0) return null;
  return (
    <ul className={styles.found} aria-label="감지한 스택과 도구">
      {found.map((finding) => (
        <li key={finding} className="chip">
          {requirementLabel(finding)}
        </li>
      ))}
    </ul>
  );
}

export function DirectorySection({
  anchor,
  section,
  unit,
  items,
  recs,
  selection,
  onToggle,
  onSelectAll,
  onClear,
}: {
  anchor: string;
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
  const name = sectionName(section);

  return (
    <section id={anchor} className={styles.section} aria-labelledby={headingId}>
      <div className={styles.head}>
        <Icon name="folder" size={22} />
        <h2 id={headingId} className={section && section !== "." ? "mono" : undefined}>
          {name}
        </h2>
        {unit && <Findings unit={unit} />}
        <div className={styles.actions}>
          <button
            type="button"
            className="button"
            aria-label={`${name} 모두 고르기`}
            onClick={onSelectAll}
          >
            모두 고르기
          </button>
          <button type="button" className="link" aria-label={`${name} 모두 해제`} onClick={onClear}>
            해제
          </button>
        </div>
      </div>
      {unit && <EvidenceList label="감지 근거 보기" evidence={unit.evidence} />}
      <ul className={styles.items}>
        {items.map((item) => (
          <ItemCard
            key={item.id}
            item={item}
            section={section}
            unit={unit}
            recs={recs}
            selection={selection}
            onToggle={(on) => onToggle(item.id, on)}
          />
        ))}
      </ul>
    </section>
  );
}
