"use client";

import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import type { Me } from "@/lib/types";
import { useRequest } from "@/lib/useRequest";
import { ErrorNotice } from "./ErrorNotice";
import { SignedOut } from "./SignedOut";
import { Workspace } from "./Workspace";

export function HomeView() {
  const params = useSearchParams();
  const error = params.get("error");
  const me = useRequest("me", () => api<Me>("/me", { signedOutOk: true }));

  if (me.data) return <Workspace login={me.data.login} initialRepo={params.get("repo")} />;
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
