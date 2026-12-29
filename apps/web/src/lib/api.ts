import { goTo } from "./navigate";
import type { ErrorResponse } from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly detail: string,
    readonly retryAt: Date | null = null,
  ) {
    super(detail);
  }
}

export async function api<T>(
  path: string,
  options: { method?: "POST"; body?: unknown; signedOutOk?: boolean } = {},
): Promise<T> {
  const hasBody = options.body !== undefined;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? (hasBody ? "POST" : "GET"),
      credentials: "include",
      headers: hasBody ? { "Content-Type": "application/json" } : undefined,
      body: hasBody ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "network", "");
  }
  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (response.ok && data !== null) return data as T;

  const error = (data as ErrorResponse | null)?.error;
  if (response.status === 401 && !options.signedOutOk) goTo("/?error=session_expired");
  // A failure without our error body means the proxy could not reach the API.
  if (!error && response.status >= 500) throw new ApiError(0, "network", "");
  const wait = error?.retry_after;
  throw new ApiError(
    response.status,
    error?.code ?? "unknown",
    error?.message ?? "",
    wait == null ? null : new Date(Date.now() + wait * 1000),
  );
}

export function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(-1, "unknown", "");
}

const CODE_MESSAGE: Record<string, string> = {
  base_changed: "그사이 기준 브랜치가 바뀌었어요.",
  preview_changed: "미리본 내용과 지금 결과가 달라졌어요.",
  empty_repository: "아직 커밋이 없는 저장소예요. 첫 커밋을 올린 뒤 다시 시도해 주세요.",
  no_write_access: "이 저장소에 쓸 권한이 없어요.",
  item_conflict: "함께 쓸 수 없는 항목을 골랐어요.",
  invalid_unit: "고른 폴더가 지금 저장소에 없거나 이름에 지원하지 않는 문자가 있어요.",
  truncated_tree: "파일이 너무 많아서 안전하게 비교할 수 없는 저장소예요.",
  invalid_settings: "기존 설정 파일을 읽을 수 없는 형식이에요. 파일을 고친 뒤 다시 시도해 주세요.",
  invalid_manifest: "기존 .harness.json이 올바르지 않아요. 파일을 고친 뒤 다시 시도해 주세요.",
  blocked_path: "파일을 넣을 자리에 다른 파일이나 링크가 있어요.",
};

export function errorMessage(error: ApiError): string {
  if (Object.hasOwn(CODE_MESSAGE, error.code)) return CODE_MESSAGE[error.code];
  switch (error.status) {
    case 0:
      return "서버에 연결하지 못했어요. 네트워크를 확인하고 다시 시도해 주세요.";
    case 401:
      return "로그인이 필요해요.";
    case 403:
      return "허용되지 않은 계정이거나 저장소 권한이 부족해요.";
    case 404:
      return "저장소나 브랜치를 찾을 수 없어요.";
    case 429: {
      const when = error.retryAt
        ? `${error.retryAt.toLocaleTimeString("ko-KR")} 이후에`
        : "잠시 뒤에";
      return `GitHub 요청 한도에 도달했어요. ${when} 다시 시도해 주세요.`;
    }
    case 502:
      return "GitHub 요청이 실패했어요. 다시 시도해 주세요.";
    case 400:
    case 409:
      return "지금 선택으로는 진행할 수 없어요.";
    default:
      return "문제가 생겼어요. 다시 시도해 주세요.";
  }
}
