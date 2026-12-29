import { KIND_LABEL } from "@/lib/labels";
import type { Kind } from "@/lib/types";
import { GitHubMark, Icon, KindTile, Logo } from "./Icon";
import styles from "./SignedOut.module.css";

const ERRORS: Record<string, string> = {
  not_allowed: "허용되지 않은 GitHub 계정이에요. 서비스 관리자에게 문의해 주세요.",
  sign_in_failed: "GitHub 로그인에 실패했어요. 다시 시도해 주세요.",
  session_expired: "로그인이 필요해요. 다시 로그인해 주세요.",
};

const EXAMPLE: { folder: string; stack: string[]; items: { id: string; kind: Kind }[] }[] = [
  { folder: "저장소 전체", stack: [], items: [{ id: "weight-guard", kind: "hook" }] },
  {
    folder: "ml/",
    stack: ["python", "pytorch"],
    items: [
      { id: "pytorch-training", kind: "skill" },
      { id: "leakage-checker", kind: "agent" },
    ],
  },
  { folder: "frontend/", stack: ["nextjs", "react"], items: [] },
];

const FILES = [
  ".claude/hooks/harness/weight-guard.mjs",
  ".claude/skills/pytorch-training/SKILL.md",
  ".claude/agents/leakage-checker.md",
  ".codex/agents/leakage-checker.toml",
];

const KINDS: [Kind, string][] = [
  ["skill", "작업 순서를 알려 줘요. 예를 들면 PyTorch 학습을 재개할 때 확인할 것들이에요."],
  ["agent", "한 가지 일을 맡아요. 예를 들면 학습과 평가 데이터가 섞였는지 찾아요."],
  ["hook", "실수를 막아요. 예를 들면 모델 가중치를 커밋하려 할 때 멈춰 세워요."],
];

export function SignedOut({ error }: { error: string | null }) {
  return (
    <main>
      <div className={styles.hero}>
        <div className={styles.top}>
          <Logo />
        </div>
        <div className={styles.intro}>
          {error && Object.hasOwn(ERRORS, error) && (
            <p className="notice error" role="alert">
              {ERRORS[error]}
            </p>
          )}
          <h1>
            내 저장소에 맞는
            <br />
            에이전트 설정을
            <br />
            PR 하나로
          </h1>
          <p className={styles.lead}>
            폴더마다 어떤 기술을 쓰는지 살펴보고, 거기에 맞는 Claude Code와 Codex 설정을 골라
            드려요.
          </p>
          <a className={styles.signIn} href="/api/auth/github">
            <GitHubMark />
            GitHub로 로그인
          </a>
        </div>
        <div className={styles.window} role="img" aria-label="폴더별 추천과 PR에 담기는 파일 예시">
          <div className={styles.repo}>
            <Icon name="branch" />
            demo/vision-app
          </div>
          {EXAMPLE.map(({ folder, stack, items }) => (
            <div key={folder} className={styles.folder}>
              <div className={styles.path}>
                <Icon name="folder" />
                <strong>{folder}</strong>
                {stack.map((name) => (
                  <span key={name} className="chip">
                    {name}
                  </span>
                ))}
              </div>
              {items.map(({ id, kind }) => (
                <div key={id} className={styles.item}>
                  <KindTile kind={kind} />
                  <strong>{id}</strong>
                  <span>{KIND_LABEL[kind]}</span>
                </div>
              ))}
              {items.length === 0 && <p>맞는 항목이 없으면 비워 둬요</p>}
            </div>
          ))}
          <div className={styles.pull}>
            {FILES.map((file) => (
              <code key={file}>{file}</code>
            ))}
          </div>
        </div>
      </div>
      <div className={styles.more}>
        <h2>PR에 이런 설정이 담겨요</h2>
        <dl className={styles.kinds}>
          {KINDS.map(([kind, does]) => (
            <div key={kind}>
              <dt>
                <KindTile kind={kind} />
                {KIND_LABEL[kind]}
              </dt>
              <dd>{does}</dd>
            </div>
          ))}
        </dl>
        <h2>내 코드는 그대로예요</h2>
        <ul className={styles.promises}>
          <li>이미 있는 파일과 겹치면 유지할지 바꿀지 직접 골라요.</li>
          <li>저장소의 코드는 읽기만 하고 실행하지 않아요.</li>
          <li>병합은 GitHub에서 확인한 뒤 직접 해요.</li>
        </ul>
      </div>
    </main>
  );
}
