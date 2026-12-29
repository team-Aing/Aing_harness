import { isHttpUrl } from "@/lib/navigate";
import type { PrResponse } from "@/lib/types";

export function PrResult({ pr }: { pr: PrResponse }) {
  return (
    <div className="notice" role="status">
      <p>
        PR #{pr.number}을 만들었어요. 브랜치는 <code>{pr.branch}</code>예요.
      </p>
      <p>GitHub에서 내용을 확인한 뒤 직접 병합해 주세요.</p>
      {isHttpUrl(pr.url) ? (
        <a className="button" href={pr.url} target="_blank" rel="noopener noreferrer">
          GitHub에서 PR 열기
        </a>
      ) : (
        <code>{pr.url}</code>
      )}
    </div>
  );
}
