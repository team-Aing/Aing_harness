"use client";

import { useState } from "react";
import { KIND_LABEL } from "@/lib/labels";
import {
  addMatching,
  buildPreviewRequest,
  defaultSections,
  hasAllMatching,
  matchSections,
  removeItems,
  selectMatching,
  setSelected,
  supports,
  type Selection,
} from "@/lib/selection";
import type {
  AnalyzeResponse,
  CatalogItem,
  CatalogResponse,
  Kind,
  Platform,
  Repo,
} from "@/lib/types";
import { usePreview } from "@/lib/usePreview";
import { ActionBar } from "./ActionBar";
import { Detected } from "./Detected";
import { ItemCard } from "./ItemCard";
import { KindSection } from "./KindSection";
import { PlatformPicker } from "./PlatformPicker";
import { PresetPanel } from "./PresetPanel";
import { PreviewView } from "./PreviewView";
import styles from "./Workbench.module.css";

const KINDS = Object.keys(KIND_LABEL) as Kind[];

// Without a result the catalog can be read, but nothing can be selected.
export function Workbench({
  repo,
  catalog,
  result,
  platforms,
  onPlatforms,
  branchEdited,
  inPreview,
  onViewChange,
  onPickRepo,
}: {
  repo?: Repo;
  catalog: CatalogResponse;
  result: AnalyzeResponse | null;
  platforms: Platform[];
  onPlatforms: (platforms: Platform[]) => void;
  branchEdited: boolean;
  inPreview: boolean;
  onViewChange: (inPreview: boolean) => void;
  onPickRepo: () => void;
}) {
  const recs = new Map((result?.recommendations ?? []).map((rec) => [rec.item_id, rec]));
  const visible = catalog.items.filter((item) => supports(item, platforms));
  const [selection, setSelection] = useState<Selection>(() => selectMatching(visible, recs, true));
  const branch = result?.base_branch ?? "";
  const unitPaths = result?.analysis.units.map((unit) => unit.path) ?? [];
  const preview = usePreview(
    buildPreviewRequest(
      { owner: repo?.owner ?? "", repo: repo?.name ?? "", base_branch: branch },
      platforms,
      selection,
      catalog.items,
    ),
  );

  // Strong matches first, then possible ones, then the rest.
  const rank = (item: CatalogItem) =>
    matchSections(item, recs).length === 0 ? 2 : recs.get(item.id)?.level === "strong" ? 0 : 1;

  return (
    <>
      <div className={styles.columns} hidden={inPreview}>
        <div className={styles.side}>
          {result && (
            <Detected
              analysis={result.analysis}
              items={visible}
              recs={recs}
              onSelection={setSelection}
            />
          )}
          <PresetPanel
            items={catalog.items}
            visible={visible}
            presets={catalog.presets}
            recs={recs}
            selection={selection}
            disabled={!result}
            onSelection={setSelection}
          />
        </div>
        <div>
          <div className={styles.toolbar}>
            <PlatformPicker platforms={platforms} onChange={onPlatforms} />
          </div>
          {KINDS.map((kind) => {
            const items = visible
              .filter((item) => item.kind === kind)
              .sort((a, b) => rank(a) - rank(b));
            if (items.length === 0) return null;
            const ids = items.map((item) => item.id);
            const allOn = hasAllMatching(selection, ids, items, recs);
            return (
              <KindSection
                key={kind}
                kind={kind}
                total={items.length}
                chosen={items.filter((item) => selection[item.id]).length}
                allOn={allOn}
                onToggleAll={
                  items.some((item) => rank(item) < 2)
                    ? () =>
                        setSelection(
                          allOn
                            ? removeItems(selection, ids)
                            : addMatching(selection, ids, items, recs).selection,
                        )
                    : undefined
                }
              >
                {items.map((item) => {
                  const sections = selection[item.id] ?? [];
                  const targets = defaultSections(item, recs, unitPaths);
                  return (
                    <ItemCard
                      key={item.id}
                      item={item}
                      rec={recs.get(item.id)}
                      sections={sections}
                      unitPaths={unitPaths}
                      partial={result?.analysis.partial ?? false}
                      clashes={sections.length ? item.conflicts.filter((id) => selection[id]) : []}
                      disabled={!result || targets.length === 0}
                      onToggle={(on) =>
                        setSelection(
                          on
                            ? { ...selection, [item.id]: targets }
                            : removeItems(selection, [item.id]),
                        )
                      }
                      onSection={(section, on) =>
                        setSelection(setSelected(selection, item.id, section, on))
                      }
                    />
                  );
                })}
              </KindSection>
            );
          })}
        </div>
      </div>
      {inPreview && repo && (
        <PreviewView
          repo={repo}
          branch={branch}
          preview={preview}
          onBack={() => onViewChange(false)}
        />
      )}
      <ActionBar
        items={visible.filter((item) => selection[item.id])}
        repo={repo}
        branch={branch}
        ready={result !== null}
        inPreview={inPreview}
        preview={preview}
        branchEdited={branchEdited}
        onPickRepo={onPickRepo}
        onPreview={() => {
          onViewChange(true);
          preview.open();
          window.scrollTo({ top: 0 });
        }}
      />
    </>
  );
}
