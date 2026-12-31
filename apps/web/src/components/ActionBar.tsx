import { needsNewPreview, type Preview } from "@/lib/usePreview";
import type { CatalogItem, Repo } from "@/lib/types";
import { KindTile } from "./Icon";
import styles from "./ActionBar.module.css";

function blockedReason(preview: Preview, readOnly: boolean): string | null {
  if (readOnly) return "읽기 전용 저장소라서 PR을 만들 수 없어요.";
  if (preview.pending) return "미리보기를 불러오는 중이에요.";
  if (!preview.data || preview.error) return "미리보기가 있어야 PR을 만들 수 있어요.";
  if (preview.stale) return "선택이 바뀌었어요. 다시 미리봐 주세요.";
  if (needsNewPreview(preview.pr.error)) return "새 미리보기를 확인해 주세요.";
  const conflicts = preview.data.files.filter((file) => file.status === "conflict").length;
  if (conflicts) return `충돌 파일 ${conflicts}개에서 어떻게 할지 골라 주세요.`;
  if (!preview.data.files.some((f) => f.status === "added" || f.status === "updated"))
    return "바뀌는 파일이 없어서 PR을 만들지 않아요.";
  return null;
}

export function ActionBar({
  items,
  repo,
  branch,
  ready,
  inPreview,
  preview,
  branchEdited,
  onPickRepo,
  onPreview,
}: {
  items: CatalogItem[];
  repo?: Repo;
  branch: string;
  // The repository is analyzed.
  ready: boolean;
  inPreview: boolean;
  preview: Preview;
  branchEdited: boolean;
  onPickRepo: () => void;
  onPreview: () => void;
}) {
  const count = items.length;
  const reason = inPreview
    ? blockedReason(preview, !repo?.can_write)
    : count === 0
      ? "항목을 먼저 골라 주세요."
      : branchEdited
        ? "바꾼 기준 브랜치를 먼저 불러와 주세요."
        : preview.stale
          ? "선택이 바뀌어서 이전 미리보기는 쓸 수 없어요."
          : null;

  if (!ready)
    return (
      <aside className={styles.dock} aria-label="PR에 담을 항목">
        <p className={styles.text}>
          {repo
            ? "분석이 끝나면 항목을 고를 수 있어요."
            : "저장소를 고르면 맞는 항목을 찾아 드려요."}
        </p>
        {!repo && (
          <button type="button" className="primary" onClick={onPickRepo}>
            저장소 고르기
          </button>
        )}
      </aside>
    );

  return (
    <aside className={styles.dock} aria-label="PR에 담을 항목">
      <span className={styles.tiles} aria-hidden="true">
        {items.slice(0, 5).map((item) => (
          <KindTile key={item.id} kind={item.kind} />
        ))}
      </span>
      <div className={styles.text}>
        <p role="status">
          <strong>{count}개</strong> 항목을 골랐어요
        </p>
        {repo && (
          <p className={styles.target}>
            {repo.owner}/{repo.name}, {branch} 브랜치
          </p>
        )}
        <p className={styles.reason} id="action-reason" role="status">
          {inPreview && preview.pr.data ? "" : reason}
        </p>
      </div>
      {!inPreview && (
        <button
          type="button"
          className="primary"
          disabled={count === 0 || branchEdited}
          aria-describedby="action-reason"
          onClick={onPreview}
        >
          변경 파일 미리보기
        </button>
      )}
      {inPreview && !preview.pr.data && (
        <button
          type="button"
          className="primary"
          disabled={reason !== null || preview.pr.sending}
          aria-describedby="action-reason"
          onClick={() => void preview.createPr()}
        >
          {preview.pr.sending ? "PR을 만드는 중이에요" : "PR 만들기"}
        </button>
      )}
    </aside>
  );
}
