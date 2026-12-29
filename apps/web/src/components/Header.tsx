"use client";

import Link from "next/link";
import { useState } from "react";
import { api, toApiError, type ApiError } from "@/lib/api";
import { goTo } from "@/lib/navigate";
import { ErrorNotice } from "./ErrorNotice";
import styles from "./Header.module.css";

export function Header({ login }: { login?: string }) {
  const [error, setError] = useState<ApiError | null>(null);

  async function signOut() {
    try {
      await api("/auth/logout", { method: "POST", signedOutOk: true });
    } catch (caught) {
      const failure = toApiError(caught);
      if (failure.status !== 401 && failure.status !== 200) return setError(failure);
    }
    goTo("/");
  }

  return (
    <header>
      <div className={styles.bar}>
        <Link href="/">aing harness</Link>
        <div className="row">
          {login && <span>{login}</span>}
          <button type="button" className={styles.signOut} onClick={signOut}>
            로그아웃
          </button>
        </div>
      </div>
      {error && <ErrorNotice error={error} onRetry={signOut} />}
    </header>
  );
}
