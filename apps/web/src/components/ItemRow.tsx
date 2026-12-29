import { FIT_LABEL, KIND_LABEL, PLATFORM_LABEL } from "@/lib/labels";
import { isSelected, matchSections, type Recommendations, type Selection } from "@/lib/selection";
import type { CatalogItem, Unit } from "@/lib/types";
import { EvidenceList } from "./EvidenceList";
import styles from "./DirectorySection.module.css";

export function ItemRow({
  item,
  section,
  unit,
  recs,
  selection,
  strap,
  onToggle,
}: {
  item: CatalogItem;
  section: string;
  unit?: Unit;
  recs: Recommendations;
  selection: Selection;
  strap: "through" | "end" | "off";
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
    <li className={styles.item} data-on={checked}>
      <span className={styles.strap} data-on={strap !== "off"} data-end={strap === "end"} />
      <span className={styles.buckle} data-on={checked} />
      <label className="check">
        <input type="checkbox" checked={checked} onChange={(e) => onToggle(e.target.checked)} />
        <span className={styles.text}>
          <span className={styles.summary}>{item.summary}</span>
          <code className="muted">{item.id}</code>
          <span className="muted">{KIND_LABEL[item.kind]}</span>
          <span className={styles.fit} data-level={fits ? rec?.level : undefined}>
            {FIT_LABEL[fits && rec ? rec.level : "not_applicable"]}
          </span>
          {item.platforms.length === 1 && (
            <span className="muted">{PLATFORM_LABEL[item.platforms[0]]} 전용</span>
          )}
        </span>
      </label>
      {clashes.length > 0 && (
        <p className={styles.clash}>{clashes.join(", ")} 항목과 함께 쓸 수 없어요.</p>
      )}
      {fits && (
        <EvidenceList label="근거 보기" evidence={local.length ? local : (rec?.evidence ?? [])} />
      )}
    </li>
  );
}
