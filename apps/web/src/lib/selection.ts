import type { CatalogItem, Choice, Platform, PreviewRequest, Recommendation } from "./types";

// Section key of repository-wide items. Unit paths are never empty.
export const REPO_SECTION = "";
export const PLATFORMS: Platform[] = ["claude", "codex"];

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

export function isSelected(selection: Selection, id: string, section: string): boolean {
  return selection[id]?.includes(section) ?? false;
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

// Adds to the current selection, so presets stack.
export function applyPreset(
  selection: Selection,
  ids: string[],
  items: CatalogItem[],
  recs: Recommendations,
): { selection: Selection; skipped: string[] } {
  let next = selection;
  const skipped: string[] = [];
  for (const id of ids) {
    const item = items.find((candidate) => candidate.id === id);
    const sections = item ? matchSections(item, recs) : [];
    if (!sections.length) skipped.push(id);
    for (const section of sections) next = setSelected(next, id, section, true);
  }
  return { selection: next, skipped };
}

export function selectSection(
  selection: Selection,
  section: string,
  items: CatalogItem[],
  recs: Recommendations,
): Selection {
  return items
    .filter((item) => matchSections(item, recs).includes(section))
    .reduce((next, item) => setSelected(next, item.id, section, true), selection);
}

export function clearSection(selection: Selection, section: string): Selection {
  return Object.keys(selection).reduce(
    (next, id) => setSelected(next, id, section, false),
    selection,
  );
}

// Matching and manually added items of one section, strongest first.
export function sectionItems(
  section: string,
  items: CatalogItem[],
  recs: Recommendations,
  selection: Selection,
): CatalogItem[] {
  const rank = (item: CatalogItem) =>
    matchSections(item, recs).includes(section)
      ? recs.get(item.id)?.level === "strong"
        ? 0
        : 1
      : 2;
  return items
    .filter((item) => rank(item) < 2 || isSelected(selection, item.id, section))
    .sort((a, b) => rank(a) - rank(b));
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
