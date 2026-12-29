import { describe, expect, it } from "vitest";
import { analyze, items } from "@/test/fixtures";
import {
  applyPreset,
  buildPreviewRequest,
  clearSection,
  REPO_SECTION,
  sectionItems,
  selectMatching,
  selectSection,
  setSelected,
} from "./selection";

const recs = new Map(analyze.recommendations.map((rec) => [rec.item_id, rec]));
const target = { owner: "octo", repo: "vision", base_branch: "main" };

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

  it("stacks a preset on the selection and reports what did not fit", () => {
    const start = { "leakage-checker": ["ml"] };
    const result = applyPreset(start, ["pytorch-training", "nextjs-arch"], items, recs);
    expect(result.selection).toEqual({ ...start, "pytorch-training": ["ml"] });
    expect(result.skipped).toEqual(["nextjs-arch"]);
  });

  it("selects and clears one directory only", () => {
    const all = selectSection({ "weight-guard": [REPO_SECTION] }, "ml", items, recs);
    expect(Object.keys(all)).toHaveLength(3);
    expect(clearSection(all, "ml")).toEqual({ "weight-guard": [REPO_SECTION] });
  });

  it("lists a manually added item in its directory after the matches", () => {
    const selection = setSelected({}, "nextjs-arch", "web", true);
    expect(sectionItems("web", items, recs, selection).map((i) => i.id)).toEqual(["nextjs-arch"]);
    expect(sectionItems("web", items, recs, {})).toEqual([]);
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
