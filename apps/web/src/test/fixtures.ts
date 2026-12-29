import { vi } from "vitest";
import type {
  AnalyzeResponse,
  CatalogItem,
  CatalogResponse,
  PreviewResponse,
  Repo,
} from "@/lib/types";

const item = (id: string, extra: Partial<CatalogItem> = {}): CatalogItem => ({
  id,
  kind: "skill",
  version: "1.0.0",
  area: "test",
  platforms: ["claude", "codex"],
  summary: `${id} 설명`,
  scope: "unit",
  conflicts: [],
  ...extra,
});

export const items = [
  item("weight-guard", { kind: "hook", scope: "repo" }),
  item("pytorch-training"),
  item("leakage-checker", { kind: "agent", platforms: ["claude"] }),
  item("nextjs-arch"),
];

export const catalog: CatalogResponse = {
  version: "1.0.0",
  items,
  presets: [
    {
      id: "vision",
      name: "비전 학습",
      description: "",
      items: ["weight-guard", "pytorch-training", "nextjs-arch"],
    },
  ],
};

export const analyze: AnalyzeResponse = {
  base_branch: "main",
  analysis: {
    commit: "abc",
    partial: false,
    warnings: [],
    units: [
      { path: "ml", stacks: ["torch"], tools: [], signals: [], evidence: [] },
      { path: "web", stacks: [], tools: [], signals: [], evidence: [] },
    ],
  },
  recommendations: [
    { item_id: "weight-guard", level: "strong", units: [], evidence: [], missing: [] },
    { item_id: "pytorch-training", level: "strong", units: ["ml"], evidence: [], missing: [] },
    { item_id: "leakage-checker", level: "possible", units: ["ml"], evidence: [], missing: [] },
    { item_id: "nextjs-arch", level: "not_applicable", units: [], evidence: [], missing: ["nextjs"] },
  ],
};

export const repo: Repo = {
  owner: "octo",
  name: "vision",
  private: true,
  default_branch: "main",
  can_write: true,
};

export const preview = (
  files: PreviewResponse["files"],
  digest = "d1",
): PreviewResponse => ({ base_sha: "abc", preview_digest: digest, files, warnings: [] });

export const failure = (status: number, code: string) =>
  [status, { error: { code, message: code, retry_after: null } }] as const;

type Reply = readonly [number, unknown];
type Handler = (body: Record<string, never>) => Reply | Promise<Reply>;

export function mockApi(routes: Record<string, Handler>) {
  const calls: { path: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    const body = init.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ path, body });
    const [status, data] = await routes[path](body as Record<string, never>);
    return new Response(JSON.stringify(data), { status });
  });
  return calls;
}
