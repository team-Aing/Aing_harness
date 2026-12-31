"use client";

import { useState } from "react";
import { sectionName } from "@/lib/labels";
import {
  buildPreviewRequest,
  clearSection,
  isSelected,
  PLATFORMS,
  REPO_SECTION,
  sectionItems,
  selectMatching,
  selectSection,
  setSelected,
  supports,
  type Selection,
} from "@/lib/selection";
import type { AnalyzeResponse, CatalogResponse, Platform, Repo } from "@/lib/types";
import { usePreview } from "@/lib/usePreview";
import { ActionBar } from "./ActionBar";
import { DirectorySection, Findings } from "./DirectorySection";
import { EvidenceList } from "./EvidenceList";
import { NotApplicable } from "./NotApplicable";
import { PlatformPicker } from "./PlatformPicker";
import { PresetPanel } from "./PresetPanel";
import { PreviewView } from "./PreviewView";
import styles from "./Workbench.module.css";

export function Workbench({
  repo,
  catalog,
  result,
  branchEdited,
  inPreview,
  onViewChange,
}: {
  repo: Repo;
  catalog: CatalogResponse;
  result: AnalyzeResponse;
  branchEdited: boolean;
  inPreview: boolean;
  onViewChange: (inPreview: boolean) => void;
}) {
  const [platforms, setPlatforms] = useState<Platform[]>(PLATFORMS);
  const [selection, setSelection] = useState<Selection>({});

  const { analysis } = result;
  const recs = new Map(result.recommendations.map((rec) => [rec.item_id, rec]));
  const visible = catalog.items.filter((item) => supports(item, platforms));
  const request = buildPreviewRequest(
    { owner: repo.owner, repo: repo.name, base_branch: result.base_branch },
    platforms,
    selection,
    catalog.items,
  );
  const preview = usePreview(request);
  const picked = visible.filter((item) => selection[item.id]);

  const sections = [REPO_SECTION, ...analysis.units.map((unit) => unit.path)].map(
    (section, index) => ({
      section,
      anchor: `section-${index}`,
      unit: analysis.units.find((unit) => unit.path === section),
      items: sectionItems(section, visible, recs, selection),
      chosen: visible.filter((item) => isSelected(selection, item.id, section)).length,
    }),
  );
  const filled = sections.filter(({ items }) => items.length > 0);
  // The repository-wide section is not a folder.
  const empty = sections.filter(({ items, unit }) => items.length === 0 && unit);

  return (
    <>
      <div hidden={inPreview}>
        <PresetPanel
          items={catalog.items}
          visible={visible}
          presets={catalog.presets}
          recs={recs}
          selection={selection}
          onSelection={setSelection}
        />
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
        <div className={styles.toolbar}>
          <PlatformPicker platforms={platforms} onChange={setPlatforms} />
          <div className="row">
            <button
              type="button"
              className="button"
              onClick={() => setSelection(selectMatching(visible, recs, true))}
            >
              확실한 항목만
            </button>
            <button
              type="button"
              className="button"
              onClick={() => setSelection(selectMatching(visible, recs, false))}
            >
              맞는 항목 모두
            </button>
            <button type="button" className="link" onClick={() => setSelection({})}>
              모두 해제
            </button>
          </div>
        </div>
        {filled.length > 1 && (
          <nav aria-label="폴더">
            <ul className={styles.folders}>
              {filled.map(({ section, anchor, items, chosen }) => (
                <li key={section}>
                  <a href={`#${anchor}`}>
                    {sectionName(section)}
                    <span data-on={chosen > 0}>
                      {chosen}/{items.length}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        )}
        {filled.map(({ section, anchor, unit, items }) => (
          <DirectorySection
            key={section}
            anchor={anchor}
            section={section}
            unit={unit}
            items={items}
            recs={recs}
            selection={selection}
            onToggle={(id, on) => setSelection(setSelected(selection, id, section, on))}
            onSelectAll={() => setSelection(selectSection(selection, section, visible, recs))}
            onClear={() => setSelection(clearSection(selection, section))}
          />
        ))}
        {empty.length > 0 && (
          <section className={styles.empty} aria-label="추천 항목이 없는 폴더">
            <h2>추천 항목이 없는 폴더</h2>
            <ul>
              {empty.map(({ section, unit }) => (
                <li key={section}>
                  <span>{sectionName(section)}</span>
                  {unit && <Findings unit={unit} />}
                  {unit && <EvidenceList label="감지 근거 보기" evidence={unit.evidence} />}
                </li>
              ))}
            </ul>
          </section>
        )}
        <NotApplicable
          items={visible}
          recs={recs}
          selection={selection}
          unitPaths={analysis.units.map((unit) => unit.path)}
          partial={analysis.partial}
          onAdd={(id, section) => setSelection(setSelected(selection, id, section, true))}
        />
      </div>
      {inPreview && (
        <PreviewView
          repo={repo}
          branch={result.base_branch}
          preview={preview}
          onBack={() => onViewChange(false)}
        />
      )}
      <ActionBar
        items={picked}
        inPreview={inPreview}
        preview={preview}
        readOnly={!repo.can_write}
        branchEdited={branchEdited}
        onPreview={() => {
          onViewChange(true);
          preview.open();
          window.scrollTo({ top: 0 });
        }}
      />
    </>
  );
}
