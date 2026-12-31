// The HTTP contract with apps/api. Change both sides together.

export type Platform = "claude" | "codex" | "antigravity";
export type Kind = "skill" | "agent" | "hook" | "rule";
export type Level = "strong" | "possible" | "not_applicable";
export type FileStatus = "added" | "updated" | "unchanged" | "conflict" | "kept";
export type Choice = "keep" | "replace";

export interface Me {
  login: string;
  avatar_url: string;
}

export interface Repo {
  owner: string;
  name: string;
  private: boolean;
  default_branch: string;
  can_write: boolean;
}

export interface ReposResponse {
  repos: Repo[];
  install_url: string;
}

export interface CatalogItem {
  id: string;
  kind: Kind;
  version: string;
  area: string;
  platforms: Platform[];
  summary: string;
  scope: "repo" | "unit";
  conflicts: string[];
}

export interface Preset {
  id: string;
  name: string;
  description: string;
  items: string[];
}

export interface CatalogResponse {
  version: string;
  items: CatalogItem[];
  presets: Preset[];
}

export interface Evidence {
  finding: string;
  file: string;
  strength: "strong" | "weak";
}

export interface Unit {
  path: string;
  stacks: string[];
  tools: string[];
  signals: string[];
  evidence: Evidence[];
}

export interface Recommendation {
  item_id: string;
  level: Level;
  units: string[];
  evidence: Evidence[];
  missing: string[];
}

export interface AnalyzeRequest {
  owner: string;
  repo: string;
  base_branch: string | null;
}

export interface AnalyzeResponse {
  base_branch: string;
  analysis: { commit: string; partial: boolean; units: Unit[]; warnings: string[] };
  recommendations: Recommendation[];
}

export interface PreviewRequest {
  owner: string;
  repo: string;
  base_branch: string;
  platforms: Platform[];
  items: { id: string; units?: string[] }[];
  conflict_choices: Record<string, Choice>;
}

export interface PreviewResponse {
  base_sha: string;
  preview_digest: string;
  files: { path: string; status: FileStatus; diff: string }[];
  warnings: string[];
}

export interface PrRequest extends PreviewRequest {
  base_sha: string;
  preview_digest: string;
}

export interface PrResponse {
  number: number;
  url: string;
  branch: string;
}

// Every non-2xx response has this body.
export interface ErrorResponse {
  error: { code: string; message: string; retry_after: number | null };
}
