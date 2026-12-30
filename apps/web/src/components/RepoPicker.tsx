"use client";

import { useEffect, useRef, useState } from "react";
import { isHttpUrl } from "@/lib/navigate";
import type { Repo, ReposResponse } from "@/lib/types";
import styles from "./RepoPicker.module.css";

// Rendered only while it is open.
export function RepoPicker({
  repos,
  install_url,
  onPick,
  onClose,
}: ReposResponse & { onPick: (repo: Repo) => void; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const [owner, setOwner] = useState<string | null>(null);
  useEffect(() => dialog.current?.showModal(), []);

  const needle = query.trim().toLowerCase();
  const found = repos.filter((repo) => repo.name.toLowerCase().includes(needle));
  const shown = found.filter((repo) => owner === null || repo.owner === owner);
  const owners = [...new Set(repos.map((repo) => repo.owner))].sort();

  const tab = (label: string, value: string | null, count: number) => (
    <button
      key={label}
      type="button"
      aria-pressed={owner === value}
      onClick={() => setOwner(value)}
    >
      <span>{label}</span> {count}
    </button>
  );

  return (
    <dialog
      ref={dialog}
      className={styles.dialog}
      aria-labelledby="picker"
      onClose={onClose}
      // Only a click on the backdrop reaches the dialog itself.
      onClick={(event) => event.target === dialog.current && onClose()}
    >
      <div className={styles.body}>
        <div className={styles.head}>
          <h2 id="picker">저장소 고르기</h2>
          <button type="button" className="button" onClick={onClose}>
            닫기
          </button>
        </div>
        {repos.length === 0 ? (
          <p className={styles.none}>
            아직 볼 수 있는 저장소가 없어요. GitHub App을 저장소에 설치한 뒤 새로고침해 주세요.
          </p>
        ) : (
          <>
            <input
              type="search"
              className={styles.search}
              aria-label="저장소 이름 검색"
              placeholder="저장소 이름 검색"
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className={styles.columns}>
              <div className={styles.owners} role="group" aria-label="소유자">
                {tab("전체", null, found.length)}
                {owners.map((name) =>
                  tab(name, name, found.filter((repo) => repo.owner === name).length),
                )}
              </div>
              <ul className={styles.repos}>
                {shown.map((repo) => (
                  <li key={`${repo.owner}/${repo.name}`}>
                    <button type="button" onClick={() => onPick(repo)}>
                      <span className={styles.name}>
                        <span>{repo.owner}/</span>
                        {repo.name}
                      </span>
                      {!repo.can_write && <span className={styles.locked}>읽기 전용</span>}
                      {repo.private && <span className="chip">비공개</span>}
                      <span className={styles.branch}>{repo.default_branch}</span>
                    </button>
                  </li>
                ))}
                {shown.length === 0 && (
                  <li className={styles.none} role="status">
                    검색 결과가 없어요. 다른 이름으로 검색해 주세요.
                  </li>
                )}
              </ul>
            </div>
          </>
        )}
        {isHttpUrl(install_url) && (
          <p className={styles.install}>
            찾는 저장소가 없나요? <a href={install_url}>다른 저장소에 App 설치하기</a>
          </p>
        )}
      </div>
    </dialog>
  );
}
