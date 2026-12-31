"use client";

import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import type { Me, ReposResponse } from "@/lib/types";
import { useRequest } from "@/lib/useRequest";
import { ErrorNotice } from "./ErrorNotice";
import { Header } from "./Header";
import { RepoList } from "./RepoList";
import { SignedOut } from "./SignedOut";

export function HomeView() {
  const error = useSearchParams().get("error");
  const me = useRequest("me", () => api<Me>("/me", { signedOutOk: true }));

  if (me.data) return <Repositories login={me.data.login} />;
  if (me.error?.status === 401) return <SignedOut error={error} />;
  if (me.error?.status === 403) return <SignedOut error="not_allowed" />;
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

function Repositories({ login }: { login: string }) {
  const repos = useRequest("repos", () => api<ReposResponse>("/repos"));
  return (
    <>
      <Header login={login} />
      <main className="page">
        <h1>어떤 저장소에 설정을 넣을까요?</h1>
        {repos.loading && (
          <p role="status" className="loading">
            저장소를 불러오는 중이에요.
          </p>
        )}
        {repos.error && <ErrorNotice error={repos.error} onRetry={repos.retry} />}
        {repos.data && <RepoList {...repos.data} />}
      </main>
    </>
  );
}
