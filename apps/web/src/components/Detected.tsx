import { requirementLabel, sectionName } from "@/lib/labels";
import { selectMatching, type Recommendations, type Selection } from "@/lib/selection";
import type { AnalyzeResponse, CatalogItem } from "@/lib/types";
import { EvidenceList } from "./EvidenceList";
import { Icon } from "./Icon";
import styles from "./Detected.module.css";

export function Detected({
  analysis,
  items,
  recs,
  onSelection,
}: {
  analysis: AnalyzeResponse["analysis"];
  items: CatalogItem[];
  recs: Recommendations;
  onSelection: (selection: Selection) => void;
}) {
  const strong = selectMatching(items, recs, true);
  const matching = selectMatching(items, recs, false);

  return (
    <section className="panel" aria-labelledby="detected">
      <div className={styles.head}>
        <div>
          <h2 id="detected">이 저장소에서 찾은 환경</h2>
          <p className="muted">확실히 맞는 항목은 미리 골라 뒀어요. 자유롭게 바꿔도 돼요.</p>
        </div>
        <div className="row">
          <button type="button" className="button" onClick={() => onSelection(strong)}>
            확실한 항목만 {Object.keys(strong).length}개
          </button>
          <button type="button" className="button" onClick={() => onSelection(matching)}>
            맞는 항목 모두 {Object.keys(matching).length}개
          </button>
          <button type="button" className="link" onClick={() => onSelection({})}>
            모두 해제
          </button>
        </div>
      </div>
      {analysis.partial && (
        <p className="notice">일부만 확인했어요. 확인하지 못한 파일이 있을 수 있어요.</p>
      )}
      {analysis.warnings.length > 0 && (
        <details className="notice">
          <summary>분석 중 알림 {analysis.warnings.length}개</summary>
          <ul>
            {analysis.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </details>
      )}
      <ul className={styles.units}>
        {analysis.units.map((unit) => (
          <li key={unit.path}>
            <span className={styles.folder}>
              <Icon name="folder" />
              {sectionName(unit.path)}
            </span>
            {[...unit.stacks, ...unit.tools, ...unit.signals].map((finding) => (
              <span key={finding} className="chip">
                {requirementLabel(finding)}
              </span>
            ))}
            <EvidenceList label="감지 근거 보기" evidence={unit.evidence} />
          </li>
        ))}
      </ul>
    </section>
  );
}
