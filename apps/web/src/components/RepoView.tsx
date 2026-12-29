"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import { isHttpUrl } from "@/lib/navigate";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  CatalogResponse,
  Repo,
  ReposResponse,
} from "@/lib/types";
import { useRequest } from "@/lib/useRequest";
import { ErrorNotice } from "./ErrorNotice";
import { Header } from "./Header";
import { Icon } from "./Icon";
import { Workbench } from "./Workbench";
import styles from "./RepoView.module.css";

export function RepoView({ owner, name }: { owner: string; name: string }) {
  const setup = useRequest("setup", () =>
    Promise.all([api<ReposResponse>("/repos"), api<CatalogResponse>("/catalog")]),
  );
  const [repos, catalog] = setup.data ?? [];
  const repo = repos?.repos.find((r) => r.owner === owner && r.name === name);

  return (
    <>
      <Header />
      <main className={styles.page}>
        <h1 className={styles.title}>
          <span>{owner}/</span>
          <wbr />
          {name}
        </h1>
        {setup.loading && (
          <p role="status" className="loading">
            저장소 정보를 불러오는 중이에요.
          </p>
        )}
        {setup.error && <ErrorNotice error={setup.error} onRetry={setup.retry} />}
        {repos && !repo && (
          <div className="notice">
            <p>이 저장소를 찾을 수 없어요. App이 설치되어 있는지 확인해 주세요.</p>
            <div className="row">
              <Link className="button" href="/">
                저장소 목록으로 가기
              </Link>
              {isHttpUrl(repos.install_url) && (
                <a className="button" href={repos.install_url}>
                  App 설치하기
                </a>
              )}
            </div>
          </div>
        )}
        {repo && catalog && <Analysis repo={repo} catalog={catalog} />}
      </main>
    </>
  );
}

function Analysis({ repo, catalog }: { repo: Repo; catalog: CatalogResponse }) {
  const [branch, setBranch] = useState(repo.default_branch);
  const [draft, setDraft] = useState(repo.default_branch);
  const [inPreview, setInPreview] = useState(false);
  const analysis = useRequest(branch, () => {
    const body: AnalyzeRequest = { owner: repo.owner, repo: repo.name, base_branch: branch };
    return api<AnalyzeResponse>("/analyze", { body });
  });

  return (
    <>
      <form
        className={styles.branch}
        hidden={inPreview}
        onSubmit={(event) => {
          event.preventDefault();
          const next = draft.trim();
          if (!next) return;
          if (next === branch) analysis.retry();
          else setBranch(next);
        }}
      >
        <label>
          <Icon name="branch" size={16} />
          기준 브랜치
          <input
            type="text"
            className="mono"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
        </label>
        <button type="submit" className="button">
          다시 불러오기
        </button>
      </form>
      {analysis.loading && (
        <p role="status" className="loading">
          저장소를 분석하는 중이에요.
        </p>
      )}
      {analysis.error && <ErrorNotice error={analysis.error} onRetry={analysis.retry} />}
      {analysis.data && (
        <Workbench
          // A new commit or branch starts with an empty selection.
          key={`${analysis.data.base_branch}@${analysis.data.analysis.commit}`}
          repo={repo}
          catalog={catalog}
          result={analysis.data}
          branchEdited={draft.trim() !== branch}
          inPreview={inPreview}
          onViewChange={setInPreview}
        />
      )}
    </>
  );
}
