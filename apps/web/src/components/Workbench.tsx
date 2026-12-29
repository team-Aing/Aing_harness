"use client";

import { useState } from "react";
import {
  buildPreviewRequest,
  clearSection,
  PLATFORMS,
  REPO_SECTION,
  sectionItems,
  selectSection,
  setSelected,
  supports,
  type Selection,
} from "@/lib/selection";
import type { AnalyzeResponse, CatalogResponse, Platform, Repo } from "@/lib/types";
import { usePreview } from "@/lib/usePreview";
import { ActionBar } from "./ActionBar";
import { DirectorySection } from "./DirectorySection";
import { NotApplicable } from "./NotApplicable";
import { PreviewView } from "./PreviewView";
import { SelectionTools } from "./SelectionTools";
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
  const count = request.items.length;

  return (
    <>
      <div hidden={inPreview}>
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
        <div className={styles.layout}>
          <SelectionTools
            items={catalog.items}
            visible={visible}
            presets={catalog.presets}
            recs={recs}
            platforms={platforms}
            onPlatforms={setPlatforms}
            selection={selection}
            onSelection={setSelection}
          />
          <div>
            {[REPO_SECTION, ...analysis.units.map((unit) => unit.path)].map((section) => (
              <DirectorySection
                key={section}
                section={section}
                unit={analysis.units.find((unit) => unit.path === section)}
                items={sectionItems(section, visible, recs, selection)}
                recs={recs}
                selection={selection}
                onToggle={(id, on) => setSelection(setSelected(selection, id, section, on))}
                onSelectAll={() => setSelection(selectSection(selection, section, visible, recs))}
                onClear={() => setSelection(clearSection(selection, section))}
              />
            ))}
            <NotApplicable
              items={visible}
              recs={recs}
              selection={selection}
              unitPaths={analysis.units.map((unit) => unit.path)}
              partial={analysis.partial}
              onAdd={(id, section) => setSelection(setSelected(selection, id, section, true))}
            />
          </div>
        </div>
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
        count={count}
        inPreview={inPreview}
        preview={preview}
        readOnly={!repo.can_write}
        branchEdited={branchEdited}
        onPreview={() => {
          onViewChange(true);
          preview.open();
        }}
      />
    </>
  );
}
