import styles from "./SignedOut.module.css";

const TREE = [
  {
    path: "my-repo/",
    items: [{ id: "weight-guard", does: "모델 가중치가 커밋되지 않게 막아요" }],
  },
  {
    path: "ml/",
    items: [
      { id: "pytorch-training", does: "학습 루프와 체크포인트를 점검해요" },
      { id: "leakage-checker", does: "학습과 평가 데이터가 섞였는지 찾아요" },
    ],
  },
  { path: "docs/", items: [] },
];

const ERRORS: Record<string, string> = {
  not_allowed: "허용되지 않은 GitHub 계정이에요. 서비스 관리자에게 문의해 주세요.",
  sign_in_failed: "GitHub 로그인에 실패했어요. 다시 시도해 주세요.",
  session_expired: "로그인이 필요해요. 다시 로그인해 주세요.",
};

export function SignedOut({ error }: { error: string | null }) {
  return (
    <main className={styles.page}>
      <div className={styles.intro}>
        {error && Object.hasOwn(ERRORS, error) && (
          <p className="notice error" role="alert">
            {ERRORS[error]}
          </p>
        )}
        <p className={styles.name}>aing harness</p>
        <h1 className={styles.title}>폴더마다 맞는 에이전트 설정을 채워요</h1>
        <p className={styles.lead}>
          저장소를 분석해 Claude Code와 Codex 설정을 추천하고, 고른 파일만 PR 하나로 보내요.
        </p>
        <a className="primary" href="/api/auth/github">
          GitHub로 로그인
        </a>
      </div>
      <div className={styles.stage}>
        <ul className={styles.tree} aria-label="폴더마다 다른 항목이 붙는 예시">
          {TREE.map((directory) => (
            <li
              key={directory.path}
              className={styles.directory}
              data-geared={directory.items.length > 0}
            >
              <span className={styles.path}>{directory.path}</span>
              {directory.items.length > 0 && (
                <ul>
                  {directory.items.map((item) => (
                    <li key={item.id}>
                      <code>{item.id}</code>
                      <span>{item.does}</span>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
