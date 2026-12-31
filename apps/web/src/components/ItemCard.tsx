import { FIT_LABEL, KIND_LABEL, PLATFORM_LABEL } from "@/lib/labels";
import { isSelected, matchSections, type Recommendations, type Selection } from "@/lib/selection";
import type { CatalogItem, Unit } from "@/lib/types";
import { EvidenceList } from "./EvidenceList";
import { KindTile } from "./Icon";
import styles from "./DirectorySection.module.css";

export function ItemCard({
  item,
  section,
  unit,
  recs,
  selection,
  onToggle,
}: {
  item: CatalogItem;
  section: string;
  unit?: Unit;
  recs: Recommendations;
  selection: Selection;
  onToggle: (on: boolean) => void;
}) {
  const checked = isSelected(selection, item.id, section);
  const rec = recs.get(item.id);
  const fits = matchSections(item, recs).includes(section);
  const clashes = checked ? item.conflicts.filter((id) => selection[id]) : [];
  // Prefer the evidence found in this directory.
  const local = (rec?.evidence ?? []).filter((e) =>
    unit?.evidence.some((u) => u.file === e.file && u.finding === e.finding),
  );

  return (
    <li className={styles.card} data-on={checked}>
      <label className={styles.pick}>
        <KindTile kind={item.kind} />
        <span className={styles.name}>
          <strong>{item.id}</strong>{" "}
          <span className="muted">
            {KIND_LABEL[item.kind]}
            {item.platforms.length === 1 && `, ${PLATFORM_LABEL[item.platforms[0]]} 전용`}
          </span>
        </span>
        <input type="checkbox" checked={checked} onChange={(e) => onToggle(e.target.checked)} />
        <span className={styles.summary}>{item.summary}</span>
      </label>
      {clashes.length > 0 && (
        <p className={styles.clash}>{clashes.join(", ")} 항목과 함께 쓸 수 없어요.</p>
      )}
      <div className={styles.foot}>
        <span className={styles.fit} data-level={fits ? rec?.level : "not_applicable"}>
          {FIT_LABEL[fits && rec ? rec.level : "not_applicable"]}
        </span>
        {fits && (
          <EvidenceList label="근거 보기" evidence={local.length ? local : (rec?.evidence ?? [])} />
        )}
      </div>
    </li>
  );
}
