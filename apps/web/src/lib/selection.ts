import type { CatalogItem, Choice, Platform, PreviewRequest, Recommendation } from "./types";

// Section key of repository-wide items. Unit paths are never empty.
export const REPO_SECTION = "";
export const PLATFORMS: Platform[] = ["claude", "codex", "antigravity"];

// Item id to the sections it is selected in.
export type Selection = Record<string, string[]>;
export type Recommendations = Map<string, Recommendation>;

export function supports(item: CatalogItem, platforms: Platform[]): boolean {
  return item.platforms.some((platform) => platforms.includes(platform));
}

export function matchSections(item: CatalogItem, recs: Recommendations): string[] {
  const rec = recs.get(item.id);
  if (!rec || rec.level === "not_applicable") return [];
  return item.scope === "repo" ? [REPO_SECTION] : rec.units;
}

export function setSelected(
  selection: Selection,
  id: string,
  section: string,
  on: boolean,
): Selection {
  const others = (selection[id] ?? []).filter((s) => s !== section);
  const next = { ...selection, [id]: on ? [...others, section] : others };
  if (next[id].length === 0) delete next[id];
  return next;
}

export function selectMatching(
  items: CatalogItem[],
  recs: Recommendations,
  strongOnly: boolean,
): Selection {
  const selection: Selection = {};
  for (const item of items) {
    if (strongOnly && recs.get(item.id)?.level !== "strong") continue;
    const sections = matchSections(item, recs);
    if (sections.length) selection[item.id] = [...sections];
  }
  return selection;
}

// Adds to the current selection, so presets stack. Folders the user chose stay as they are.
export function addMatching(
  selection: Selection,
  ids: string[],
  items: CatalogItem[],
  recs: Recommendations,
): { selection: Selection; skipped: string[] } {
  const next = { ...selection };
  const skipped: string[] = [];
  for (const id of ids) {
    const item = items.find((candidate) => candidate.id === id);
    const sections = item ? matchSections(item, recs) : [];
    if (sections.length === 0) skipped.push(id);
    else next[id] ??= [...sections];
  }
  return { selection: next, skipped };
}

export function hasAllMatching(
  selection: Selection,
  ids: string[],
  items: CatalogItem[],
  recs: Recommendations,
): boolean {
  const matching = items.filter(
    (item) => ids.includes(item.id) && matchSections(item, recs).length > 0,
  );
  return matching.length > 0 && matching.every((item) => selection[item.id]);
}

export function removeItems(selection: Selection, ids: string[]): Selection {
  return Object.fromEntries(Object.entries(selection).filter(([id]) => !ids.includes(id)));
}

// Where an item goes when it is checked. Without a match it starts in a single folder.
export function defaultSections(
  item: CatalogItem,
  recs: Recommendations,
  unitPaths: string[],
): string[] {
  const matching = matchSections(item, recs);
  if (matching.length > 0) return matching;
  if (item.scope === "repo") return [REPO_SECTION];
  return unitPaths.includes(".") ? ["."] : unitPaths.slice(0, 1);
}

export function buildPreviewRequest(
  target: { owner: string; repo: string; base_branch: string },
  platforms: Platform[],
  selection: Selection,
  items: CatalogItem[],
  choices: Record<string, Choice> = {},
): PreviewRequest {
  return {
    ...target,
    platforms: PLATFORMS.filter((platform) => platforms.includes(platform)),
    items: items
      .filter((item) => selection[item.id] && supports(item, platforms))
      .map((item) =>
        item.scope === "repo"
          ? { id: item.id }
          : { id: item.id, units: [...selection[item.id]].sort() },
      ),
    conflict_choices: choices,
  };
}
