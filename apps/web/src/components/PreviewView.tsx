import { useEffect, useRef } from "react";
import { STATUS_LABEL, STATUS_ORDER } from "@/lib/labels";
import { isOutdated, type Preview } from "@/lib/usePreview";
import { ErrorNotice } from "./ErrorNotice";
import { FileEntry } from "./FileEntry";
import { PrResult } from "./PrResult";
import styles from "./FileEntry.module.css";

export function PreviewView({ preview, onBack }: { preview: Preview; onBack: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const { data, pr } = preview;

  return (
    <section aria-labelledby="preview-heading" style={{ marginBottom: 24 }}>
      <button type="button" className="button" onClick={onBack}>
        선택으로 돌아가기
      </button>
      <h2 id="preview-heading" ref={heading} tabIndex={-1} style={{ marginTop: 16 }}>
        변경 파일 미리보기
      </h2>
      {preview.pending && <p role="status">미리보기를 불러오는 중이에요.</p>}
      {preview.error && <ErrorNotice error={preview.error} onRetry={preview.retry} />}
      {preview.stale && !preview.pending && (
        <div className="notice error" role="alert">
          <p>선택이 바뀌어서 이 미리보기는 쓸 수 없어요.</p>
          <button type="button" className="button" onClick={preview.refresh}>
            새로 미리보기
          </button>
        </div>
      )}
      {pr.error && (
        <ErrorNotice
          error={pr.error}
          onRetry={isOutdated(pr.error) ? preview.refresh : undefined}
          retryLabel="새로 미리보기"
        />
      )}
      {pr.data && <PrResult pr={pr.data} />}
      {data?.warnings.map((warning) => (
        <p key={warning} className="notice">
          {warning}
        </p>
      ))}
      {data &&
        STATUS_ORDER.map((status) => {
          const files = data.files.filter((file) => file.status === status);
          if (files.length === 0) return null;
          return (
            <section
              key={status}
              className={styles.group}
              data-status={status}
              aria-label={STATUS_LABEL[status]}
            >
              <h3>
                {STATUS_LABEL[status]} {files.length}개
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
