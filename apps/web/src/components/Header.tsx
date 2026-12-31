"use client";

import Link from "next/link";
import { useState } from "react";
import { api, toApiError, type ApiError } from "@/lib/api";
import { goTo } from "@/lib/navigate";
import { ErrorNotice } from "./ErrorNotice";
import { Logo } from "./Icon";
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
    <>
      <header className={styles.bar}>
        <Link href="/" className={styles.home}>
          <Logo />
        </Link>
        {login && (
          <div className="row">
            <span className={styles.login}>{login}</span>
            <button type="button" className="link" onClick={signOut}>
              로그아웃
            </button>
          </div>
        )}
      </header>
      {error && <ErrorNotice error={error} onRetry={signOut} />}
    </>
  );
}
