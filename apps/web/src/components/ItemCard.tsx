import { FIT_LABEL, KIND_LABEL, PLATFORM_LABEL, requirementLabel, sectionName } from "@/lib/labels";
import { matchSections } from "@/lib/selection";
import type { CatalogItem, Recommendation } from "@/lib/types";
import { EvidenceList } from "./EvidenceList";
import { KindTile } from "./Icon";
import styles from "./ItemCard.module.css";

export function ItemCard({
  item,
  rec,
  sections,
  unitPaths,
  partial,
  clashes,
  disabled,
  onToggle,
  onSection,
}: {
  item: CatalogItem;
  // Missing until a repository is analyzed.
  rec?: Recommendation;
  sections: string[];
  unitPaths: string[];
  partial: boolean;
  clashes: string[];
  disabled: boolean;
  onToggle: (on: boolean) => void;
  onSection: (section: string, on: boolean) => void;
}) {
  const checked = sections.length > 0;
  const matching = rec ? matchSections(item, new Map([[item.id, rec]])) : [];
  const fits = matching.length > 0;
  const misplaced = checked && rec && sections.some((section) => !matching.includes(section));

  return (
    <li className={styles.card} aria-label={item.id} data-on={checked} data-fits={!rec || fits}>
      <label className={styles.pick}>
        <KindTile kind={item.kind} />
        <span className={styles.name}>
          <strong>{item.id}</strong>{" "}
          <span className="muted">
            {KIND_LABEL[item.kind]}
            {item.platforms.length === 1 && `, ${PLATFORM_LABEL[item.platforms[0]]} 전용`}
          </span>
        </span>
        <input
          type="checkbox"
          checked={checked}
          disabled={disabled}
          onChange={(e) => onToggle(e.target.checked)}
        />
        <span className={styles.summary}>{item.summary}</span>
      </label>
      {clashes.length > 0 && (
        <p className={styles.clash}>{clashes.join(", ")} 항목과 함께 쓸 수 없어요.</p>
      )}
      {misplaced && (
        <p className={styles.warning} role="status">
          {fits ? "맞는 근거가 없는 폴더도 골랐어요." : "이 저장소에 맞지 않을 수 있어요."}
        </p>
      )}
      {checked && item.scope === "unit" && (
        <details className={styles.folders} open={!fits}>
          <summary>
            적용할 폴더 <strong>{sections.map(sectionName).join(", ")}</strong>
          </summary>
          <div>
            {unitPaths.map((path) => (
              <label key={path} className="check">
                <input
                  type="checkbox"
                  checked={sections.includes(path)}
                  onChange={(e) => onSection(path, e.target.checked)}
                />
                {sectionName(path)}
              </label>
            ))}
          </div>
        </details>
      )}
      {rec && (
        <div className={styles.foot}>
          <span className={styles.fit} data-level={rec.level}>
            {FIT_LABEL[rec.level]}
          </span>
          {fits && <EvidenceList label="근거 보기" evidence={rec.evidence} />}
          {!fits && rec.missing.length > 0 && (
            <p className={styles.missing}>
              {partial ? "일부만 확인한 결과에서 찾지 못한 조건: " : "찾지 못한 조건: "}
              {rec.missing.map(requirementLabel).join(", ")}
            </p>
          )}
        </div>
      )}
    </li>
  );
}
