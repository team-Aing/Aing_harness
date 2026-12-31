import { useEffect, useRef } from "react";
import { STATUS_LABEL, STATUS_ORDER } from "@/lib/labels";
import type { Repo } from "@/lib/types";
import { isUnknownResult, needsNewPreview, type Preview } from "@/lib/usePreview";
import { ErrorNotice } from "./ErrorNotice";
import { FileEntry } from "./FileEntry";
import { Icon } from "./Icon";
import { PrResult } from "./PrResult";
import styles from "./FileEntry.module.css";

export function PreviewView({
  repo,
  branch,
  preview,
  onBack,
}: {
  repo: Repo;
  branch: string;
  preview: Preview;
  onBack: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const { data, pr } = preview;
  const outcome = useRef<HTMLDivElement>(null);
  // The button is in the bottom bar, so bring the result into view.
  useEffect(() => {
    if (pr.data || pr.error) outcome.current?.focus();
  }, [pr.data, pr.error]);

  return (
    <section aria-labelledby="preview-heading">
      <button type="button" className={styles.back} disabled={pr.sending} onClick={onBack}>
        <Icon name="back" />
        선택으로 돌아가기
      </button>
      <h2 id="preview-heading" ref={heading} tabIndex={-1} className={styles.heading}>
        변경 파일 미리보기
      </h2>
      <p className={styles.target}>
        <code>{branch}</code> 브랜치로 PR을 보내요.
      </p>
      {preview.pending && (
        <p role="status" className="loading">
          미리보기를 불러오는 중이에요.
        </p>
      )}
      {preview.error && <ErrorNotice error={preview.error} onRetry={preview.retry} />}
      {preview.stale && !preview.pending && (
        <div className="notice error" role="alert">
          <p>선택이 바뀌어서 이 미리보기는 쓸 수 없어요.</p>
          <button type="button" className="button" onClick={preview.refresh}>
            새로 미리보기
          </button>
        </div>
      )}
      <div ref={outcome} tabIndex={-1}>
        {pr.error && !isUnknownResult(pr.error) && (
          <ErrorNotice
            error={pr.error}
            onRetry={needsNewPreview(pr.error) ? preview.refresh : undefined}
            retryLabel="새로 미리보기"
          />
        )}
        {isUnknownResult(pr.error) && (
          <div className="notice error" role="alert">
            <p>PR이 만들어졌는지 확인하지 못했어요. 다시 만들기 전에 GitHub에서 확인해 주세요.</p>
            <div className="row">
              <a
                className="button"
                href={`https://github.com/${encodeURIComponent(repo.owner)}/${encodeURIComponent(repo.name)}/pulls`}
                target="_blank"
                rel="noopener noreferrer"
              >
                GitHub에서 PR 목록 보기
              </a>
              <button type="button" className="button" onClick={preview.refresh}>
                새로 미리보기
              </button>
            </div>
          </div>
        )}
        {pr.data && <PrResult pr={pr.data} />}
      </div>
      {data?.warnings.map((warning) => (
        <p key={warning} className="notice">
          {warning}
        </p>
      ))}
      {data &&
        STATUS_ORDER.map((status) => {
          const files = data.files.filter(
            (file) => (preview.groups[file.path] ?? file.status) === status,
          );
          if (files.length === 0) return null;
          return (
            <section
              key={status}
              className={styles.group}
              data-status={status}
              aria-label={STATUS_LABEL[status]}
            >
              <h3>
                <span className={styles.status}>{STATUS_LABEL[status]}</span> {files.length}개
              </h3>
              {files.map((file) => (
                <FileEntry
                  key={file.path}
                  file={file}
                  choice={preview.choices[file.path]}
                  // A created PR is final; choices only matter before it.
                  locked={preview.stale || pr.sending || pr.data !== undefined}
                  onChoose={(choice) => preview.choose(file.path, choice)}
                />
              ))}
            </section>
          );
        })}
    </section>
  );
}
