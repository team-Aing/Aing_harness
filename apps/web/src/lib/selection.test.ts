import { describe, expect, it } from "vitest";
import { analyze, items } from "@/test/fixtures";
import {
  addMatching,
  buildPreviewRequest,
  defaultSections,
  hasAllMatching,
  removeItems,
  REPO_SECTION,
  selectMatching,
} from "./selection";

const recs = new Map(analyze.recommendations.map((rec) => [rec.item_id, rec]));
const target = { owner: "octo", repo: "vision", base_branch: "main" };
const byId = (id: string) => items.find((item) => item.id === id)!;

describe("selection", () => {
  it("selects strong and possible matches, or only strong ones", () => {
    expect(selectMatching(items, recs, false)).toEqual({
      "weight-guard": [REPO_SECTION],
      "pytorch-training": ["ml"],
      "leakage-checker": ["ml"],
    });
    expect(Object.keys(selectMatching(items, recs, true))).toEqual([
      "weight-guard",
      "pytorch-training",
    ]);
  });

  it("stacks items on the selection and reports what did not fit", () => {
    const start = { "leakage-checker": ["ml"] };
    const result = addMatching(start, ["pytorch-training", "nextjs-arch"], items, recs);
    expect(result.selection).toEqual({ ...start, "pytorch-training": ["ml"] });
    expect(result.skipped).toEqual(["nextjs-arch"]);
  });

  it("keeps the folders the user chose when a preset adds the same item", () => {
    const start = { "pytorch-training": ["web"] };
    expect(addMatching(start, ["pytorch-training"], items, recs).selection).toEqual(start);
  });

  it("counts a preset as on when every matching item is selected", () => {
    const ids = ["pytorch-training", "nextjs-arch"];
    expect(hasAllMatching({ "pytorch-training": ["ml"] }, ids, items, recs)).toBe(true);
    expect(hasAllMatching({}, ids, items, recs)).toBe(false);
    expect(hasAllMatching({}, ["nextjs-arch"], items, recs)).toBe(false);
    expect(removeItems({ "pytorch-training": ["ml"], "weight-guard": [""] }, ids)).toEqual({
      "weight-guard": [""],
    });
  });

  it("places an item in its matching folders, or in one folder when none match", () => {
    const paths = ["ml", "web"];
    expect(defaultSections(byId("pytorch-training"), recs, paths)).toEqual(["ml"]);
    expect(defaultSections(byId("nextjs-arch"), recs, paths)).toEqual(["ml"]);
    expect(defaultSections(byId("nextjs-arch"), recs, ["ml", "."])).toEqual(["."]);
    expect(defaultSections(byId("nextjs-arch"), recs, [])).toEqual([]);
    expect(defaultSections(byId("weight-guard"), new Map(), [])).toEqual([REPO_SECTION]);
  });

  it("builds a request without units for repo items and without unsupported platforms", () => {
    const selection = {
      "weight-guard": [REPO_SECTION],
      "pytorch-training": ["web", "ml"],
      "leakage-checker": ["ml"],
    };
    expect(buildPreviewRequest(target, ["codex"], selection, items)).toEqual({
      ...target,
      platforms: ["codex"],
      items: [{ id: "weight-guard" }, { id: "pytorch-training", units: ["ml", "web"] }],
      conflict_choices: {},
    });
  });
});
