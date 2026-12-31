import { KIND_LABEL } from "@/lib/labels";
import type { Kind } from "@/lib/types";
import { GitHubMark, KindTile, Logo } from "./Icon";
import styles from "./SignedOut.module.css";

const SIGN_IN = "/api/auth/github";

const ERRORS: Record<string, string> = {
  not_allowed: "허용되지 않은 GitHub 계정이에요. 서비스 관리자에게 문의해 주세요.",
  sign_in_failed: "GitHub 로그인에 실패했어요. 다시 시도해 주세요.",
  session_expired: "로그인이 필요해요. 다시 로그인해 주세요.",
};

// From the bottom layer to the top one.
const LAYERS: { name: string; kinds: Kind[] }[] = [
  { name: "my-repo/", kinds: ["hook"] },
  { name: "frontend/", kinds: [] },
  { name: "ml/", kinds: ["skill", "agent"] },
];

const STEPS = [
  ["폴더마다 들여다봐요.", "같은 저장소라도 폴더마다 쓰는 기술이 다르니까요."],
  ["맞는 설정만 끼워요.", "근거를 찾은 폴더에만 추천하고, 없으면 비워 둬요."],
  ["PR 하나로 받아요.", "바뀌는 파일을 모두 확인한 뒤에 보내요."],
];

const KINDS: [Kind, string, string][] = [
  ["skill", "순서를 알려 줘요", "PyTorch 학습을 재개할 때 무엇부터 확인할지 알고 시작해요."],
  ["agent", "한 가지를 맡아요", "학습과 평가 데이터가 섞였는지 코드를 고치지 않고 찾아요."],
  ["hook", "실수를 막아요", "모델 가중치를 커밋하려 하면 그 자리에서 멈춰 세워요."],
];

export function SignedOut({ error }: { error: string | null }) {
  return (
    <main className={styles.page}>
      <div className={styles.bar}>
        <Logo />
        <a href={SIGN_IN}>로그인</a>
      </div>
      <div className={styles.story}>
        <div className={styles.stage}>
          <div className={styles.intro}>
            {error && Object.hasOwn(ERRORS, error) && (
              <p className="notice error" role="alert">
                {ERRORS[error]}
              </p>
            )}
            <h1>
              내 저장소에 딱 맞는
              <br />
              에이전트 설정.
            </h1>
            <p>Claude Code와 Codex 설정을 폴더별로 골라 PR 하나로 보내요.</p>
            <a className={styles.signIn} href={SIGN_IN}>
              <GitHubMark />
              GitHub로 로그인
            </a>
          </div>
          <div className={styles.scene} aria-hidden="true">
            <div className={styles.object}>
              {LAYERS.map(({ name, kinds }) => (
                <div key={name} className={styles.layer}>
                  <span className={styles.name}>{name}</span>
                  {kinds.map((kind) => (
                    <span key={kind} className={styles.slot}>
                      <span className={styles.module}>
                        <KindTile kind={kind} />
                      </span>
                    </span>
                  ))}
                </div>
              ))}
            </div>
          </div>
          <ol className={styles.steps}>
            {STEPS.map(([title, detail]) => (
              <li key={title}>
                <h2>{title}</h2>
                <p>{detail}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
      <section className={styles.kinds} aria-labelledby="kinds">
        <h2 id="kinds">
          에이전트가 일하는 방식을
          <br />
          저장소에 심어요.
        </h2>
        <ul>
          {KINDS.map(([kind, title, detail]) => (
            <li key={kind} data-kind={kind}>
              <KindTile kind={kind} />
              <h3>
                {KIND_LABEL[kind]}
                <br />
                {title}
              </h3>
              <p>{detail}</p>
            </li>
          ))}
        </ul>
      </section>
      <section className={styles.promise}>
        <h2>
          내 코드는 그대로.
          <br />
          결정도 내가.
        </h2>
        <p>
          겹치는 파일은 유지할지 바꿀지 직접 고르고, 저장소의 코드는 실행하지 않아요. 병합은
          GitHub에서 확인한 뒤 직접 해요.
        </p>
      </section>
    </main>
  );
}
