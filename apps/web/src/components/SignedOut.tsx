import { GitHubMark, Logo } from "./Icon";
import styles from "./SignedOut.module.css";

const SIGN_IN = "/api/auth/github";

const ERRORS: Record<string, string> = {
  not_allowed: "허용되지 않은 GitHub 계정이에요. 서비스 관리자에게 문의해 주세요.",
  sign_in_failed: "GitHub 로그인에 실패했어요. 다시 시도해 주세요.",
  session_expired: "로그인이 필요해요. 다시 로그인해 주세요.",
};

// Real catalog items and the paths that a pull request gives them.
const FILES = [
  {
    path: ".claude/skills/pytorch-training/SKILL.md",
    folder: "ml/",
    detail: "PyTorch 학습 루프와 체크포인트를 다룰 때 따를 순서",
  },
  {
    path: ".claude/agents/leakage-checker.md",
    folder: "ml/",
    detail: "학습과 평가 데이터가 섞였는지 찾는 읽기 전용 에이전트",
  },
  {
    path: ".claude/skills/nextjs-arch/SKILL.md",
    folder: "frontend/",
    detail: "서버와 클라이언트 경계, 캐싱을 점검하는 방법",
  },
  {
    path: ".claude/hooks/harness/weight-guard.mjs",
    folder: "저장소 전체",
    detail: "모델 가중치를 커밋하려고 하면 막는 훅",
  },
];

const FACTS = [
  [
    "폴더마다 따로 봐요",
    "frontend/는 Next.js, ml/은 PyTorch라면 추천도 다르게 해요. 어떤 파일을 보고 골랐는지도 보여 줘요.",
  ],
  [
    "보내기 전에 전부 확인해요",
    "추가되거나 바뀌는 파일을 한 줄씩 볼 수 있어요. 이미 있는 파일과 겹치면 어느 쪽을 쓸지 직접 골라요.",
  ],
  [
    "코드는 실행하지 않아요",
    "저장소의 파일을 읽기만 해요. 병합도 GitHub에서 직접 해요.",
  ],
];

export function SignedOut({ error }: { error: string | null }) {
  return (
    <main>
      <div className={styles.bar}>
        <Logo />
        <a href={SIGN_IN}>로그인</a>
      </div>
      <div className={styles.page}>
        {error && Object.hasOwn(ERRORS, error) && (
          <p className="notice error" role="alert">
            {ERRORS[error]}
          </p>
        )}
        <div className={styles.intro}>
          <h1>
            Claude Code와 Codex 설정을
            <br />
            저장소에 맞춰 PR로 보내 드려요
          </h1>
          <p>
            저장소를 고르면 폴더마다 쓰는 기술을 확인해서 맞는 스킬, 에이전트, 훅을 추천해요.
          </p>
          <a className="primary" href={SIGN_IN}>
            <GitHubMark />
            GitHub로 로그인
          </a>
        </div>
        <figure className={styles.example}>
          <figcaption>
            frontend/와 ml/이 있는 저장소라면 이런 파일이 추가돼요
          </figcaption>
          <ul>
            {FILES.map((file) => (
              <li key={file.path}>
                <code>{file.path}</code>
                <span>{file.detail}</span>
                <span className={styles.folder}>{file.folder}</span>
              </li>
            ))}
          </ul>
        </figure>
        <dl className={styles.facts}>
          {FACTS.map(([title, detail]) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{detail}</dd>
            </div>
          ))}
        </dl>
      </div>
    </main>
  );
}
