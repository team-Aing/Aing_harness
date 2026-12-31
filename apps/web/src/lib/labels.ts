import type { FileStatus, Kind, Level, Platform } from "./types";

export const PLATFORM_LABEL: Record<Platform, string> = {
  claude: "Claude Code",
  codex: "Codex",
  antigravity: "Antigravity",
};

export const KIND_LABEL: Record<Kind, string> = {
  skill: "스킬",
  agent: "에이전트",
  hook: "훅",
  rule: "규칙",
};

export const FIT_LABEL: Record<Level, string> = {
  strong: "확실히 맞아요",
  possible: "맞을 수 있어요",
  not_applicable: "맞는 근거를 찾지 못했어요",
};

// Display order of the preview groups.
export const STATUS_ORDER: FileStatus[] = ["conflict", "added", "updated", "kept", "unchanged"];

export const STATUS_LABEL: Record<FileStatus, string> = {
  conflict: "충돌",
  added: "새로 추가",
  updated: "수정",
  kept: "내 파일 유지",
  unchanged: "변경 없음",
};

export const sectionName = (section: string) =>
  section === "" ? "저장소 전체" : section === "." ? "루트 폴더" : `${section}/`;

const SIGNAL_LABEL: Record<string, string> = {
  training_code: "학습 코드",
  dataset_config: "데이터셋 설정",
  model_serving: "모델 서빙",
  notebooks: "노트북",
  database: "데이터베이스",
};

export const requirementLabel = (requirement: string) =>
  requirement
    .split("|")
    .map((name) => SIGNAL_LABEL[name] ?? name)
    .join(" 또는 ");
