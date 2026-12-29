"use client";

import Link from "next/link";
import { useState } from "react";
import { isHttpUrl } from "@/lib/navigate";
import type { ReposResponse } from "@/lib/types";
import styles from "./RepoList.module.css";

export function RepoList({ repos, install_url }: ReposResponse) {
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const found = repos.filter((repo) => repo.name.toLowerCase().includes(needle));
  const owners = [...new Set(found.map((repo) => repo.owner))].sort();
  const install = isHttpUrl(install_url) && <a href={install_url}>다른 저장소에 App 설치하기</a>;

  if (repos.length === 0) {
    return (
      <div className="notice">
        <p>아직 볼 수 있는 저장소가 없어요. GitHub App을 저장소에 설치한 뒤 새로고침해 주세요.</p>
        {install}
      </div>
    );
  }

  return (
    <>
      <div className="row" style={{ marginBottom: 16 }}>
        <label className="row">
          저장소 이름 검색
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        {install}
      </div>
      {found.length === 0 && <p role="status">검색 결과가 없어요. 다른 이름으로 검색해 주세요.</p>}
      {owners.map((owner) => (
        <section key={owner} aria-label={owner}>
          <h2>{owner}</h2>
          <ul className={styles.list}>
            {found
              .filter((repo) => repo.owner === owner)
              .map((repo) => (
                <li key={repo.name} className="row">
                  <Link href={`/r/${encodeURIComponent(owner)}/${encodeURIComponent(repo.name)}`}>
                    {repo.name}
                  </Link>
                  {repo.private && <span className="muted">비공개</span>}
                  {!repo.can_write && <span className="muted">읽기 전용</span>}
                </li>
              ))}
          </ul>
        </section>
      ))}
    </>
  );
}
