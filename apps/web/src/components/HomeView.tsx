"use client";

import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import type { Me } from "@/lib/types";
import { useRequest } from "@/lib/useRequest";
import { ErrorNotice } from "./ErrorNotice";
import { Workspace } from "./Workspace";

const ERRORS: Record<string, string> = {
  not_allowed: "허용되지 않은 GitHub 계정이에요. 서비스 관리자에게 문의해 주세요.",
  sign_in_failed: "GitHub에 연결하지 못했어요. 다시 시도해 주세요.",
  session_expired: "GitHub 연결이 끝났어요. 저장소를 다시 골라 주세요.",
};

export function HomeView() {
  const params = useSearchParams();
  const me = useRequest("me", () => api<Me>("/me", { signedOutOk: true }));

  if (me.data) return <Workspace login={me.data.login} initialRepo={params.get("repo")} />;
  // Without a GitHub connection the catalog can still be read.
  if (me.error?.status === 401 || me.error?.status === 403) {
    const error = me.error.status === 403 ? "not_allowed" : (params.get("error") ?? "");
    return (
      <Workspace
        initialRepo={null}
        notice={Object.hasOwn(ERRORS, error) ? ERRORS[error] : undefined}
      />
    );
  }
  return (
    <main className="page">
      {me.error ? (
        <ErrorNotice error={me.error} onRetry={me.retry} />
      ) : (
        <p role="status" className="loading">
          불러오는 중이에요.
        </p>
      )}
    </main>
  );
}
