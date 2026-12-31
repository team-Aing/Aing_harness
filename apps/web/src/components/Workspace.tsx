"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { goTo } from "@/lib/navigate";
import { PLATFORMS } from "@/lib/selection";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  CatalogResponse,
  Platform,
  Repo,
  ReposResponse,
} from "@/lib/types";
import { useRequest } from "@/lib/useRequest";
import { ErrorNotice } from "./ErrorNotice";
import { Header } from "./Header";
import { Icon } from "./Icon";
import { RepoPicker } from "./RepoPicker";
import { Workbench } from "./Workbench";
import styles from "./Workspace.module.css";

// Set while GitHub is being connected, so the repository list opens afterwards.
const PICK_KEY = "pick-repository";

const fullName = (repo: Repo) => `${repo.owner}/${repo.name}`;

export function Workspace({
  login,
  initialRepo,
  notice,
}: {
  // Missing until GitHub is connected.
  login?: string;
  initialRepo: string | null;
  notice?: string;
}) {
  const setup = useRequest("setup", () =>
    Promise.all([
      login ? api<ReposResponse>("/repos") : { repos: [], install_url: "" },
      api<CatalogResponse>("/catalog"),
    ]),
  );

  return (
    <>
      <Header login={login} />
      <main className={styles.page}>
        <h1>AI 하네스 보내기</h1>
        <p className={styles.lead}>폴더마다 맞는 스킬, 에이전트, 훅을 골라 PR 하나로 보내요.</p>
        {notice && (
          <p className="notice error" role="alert">
            {notice}
          </p>
        )}
        {setup.loading && (
          <p role="status" className="loading">
            저장소와 항목을 불러오는 중이에요.
          </p>
        )}
        {setup.error && <ErrorNotice error={setup.error} onRetry={setup.retry} />}
        {setup.data && (
          <Flow
            connected={login !== undefined}
            repos={setup.data[0]}
            catalog={setup.data[1]}
            initialRepo={initialRepo}
          />
        )}
      </main>
    </>
  );
}

function Flow({
  connected,
  repos,
  catalog,
  initialRepo,
}: {
  connected: boolean;
  repos: ReposResponse;
  catalog: CatalogResponse;
  initialRepo: string | null;
}) {
  const [repo, setRepo] = useState(() => repos.repos.find((r) => fullName(r) === initialRepo));
  const [branch, setBranch] = useState(repo?.default_branch ?? "");
  const [draft, setDraft] = useState(branch);
  const [platforms, setPlatforms] = useState<Platform[]>(PLATFORMS);
  const [picking, setPicking] = useState(
    () => connected && sessionStorage.getItem(PICK_KEY) !== null,
  );
  const [inPreview, setInPreview] = useState(false);
  const target = repo ? `${fullName(repo)}@${branch}` : "";
  const analysis = useRequest(target, async () => {
    if (!repo) return null;
    const body: AnalyzeRequest = { owner: repo.owner, repo: repo.name, base_branch: branch };
    return api<AnalyzeResponse>("/analyze", { body });
  });
  const result = analysis.data ?? null;

  useEffect(() => {
    if (connected) sessionStorage.removeItem(PICK_KEY);
  }, [connected]);

  function openPicker() {
    if (connected) return setPicking(true);
    sessionStorage.setItem(PICK_KEY, "1");
    goTo("/api/auth/github");
  }

  function pick(next: Repo) {
    setPicking(false);
    setRepo(next);
    setBranch(next.default_branch);
    setDraft(next.default_branch);
    // A reload opens the same repository.
    window.history.replaceState(null, "", `/?repo=${encodeURIComponent(fullName(next))}`);
  }

  return (
    <>
      <section className="panel" aria-labelledby="target" hidden={inPreview}>
        <h2 id="target">보낼 곳</h2>
        <p className="muted">
          {connected
            ? "저장소를 고르면 바로 분석해서 맞는 항목을 찾아요."
            : "저장소를 고를 때 GitHub 계정을 한 번만 연결하면 돼요."}
        </p>
        <form
          className={styles.target}
          onSubmit={(event) => {
            event.preventDefault();
            const next = draft.trim();
            if (!next) return;
            if (next === branch) analysis.retry();
            else setBranch(next);
          }}
        >
          <div className={styles.field}>
            저장소
            <button type="button" className={styles.repo} onClick={openPicker}>
              <Icon name="folder" />
              <span>{repo ? fullName(repo) : "저장소를 골라 주세요"}</span>
              <span className={styles.change}>{repo ? "바꾸기" : "고르기"}</span>
            </button>
          </div>
          <div className={styles.field}>
            <label htmlFor="branch">기준 브랜치</label>
            <div className="row">
              <input
                id="branch"
                type="text"
                disabled={!repo}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
              />
              <button type="submit" className="button" disabled={!repo}>
                다시 불러오기
              </button>
            </div>
          </div>
        </form>
      </section>
      {initialRepo && !repo && (
        <p className="notice">
          {initialRepo} 저장소를 찾을 수 없어요. App이 설치되어 있는지 확인해 주세요.
        </p>
      )}
      {repo && analysis.loading && (
        <p role="status" className="loading">
          저장소를 분석하는 중이에요.
        </p>
      )}
      {analysis.error && <ErrorNotice error={analysis.error} onRetry={analysis.retry} />}
      <Workbench
        // A new repository, branch, or commit starts with a new selection.
        key={result ? `${target}@${result.analysis.commit}` : "catalog"}
        repo={repo}
        catalog={catalog}
        result={result}
        platforms={platforms}
        onPlatforms={setPlatforms}
        branchEdited={draft.trim() !== branch}
        inPreview={inPreview}
        onViewChange={setInPreview}
        onPickRepo={openPicker}
      />
      {picking && <RepoPicker {...repos} onPick={pick} onClose={() => setPicking(false)} />}
    </>
  );
}
