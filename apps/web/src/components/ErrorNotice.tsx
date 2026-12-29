import { type ApiError, CODE_MESSAGE, errorMessage } from "@/lib/api";

export function ErrorNotice({
  error,
  onRetry,
  retryLabel = "다시 시도",
}: {
  error: ApiError;
  onRetry?: () => void;
  retryLabel?: string;
}) {
  // The server explains the remaining rejected requests in English.
  const showDetail =
    (error.status === 400 || error.status === 409) &&
    error.detail !== "" &&
    !Object.hasOwn(CODE_MESSAGE, error.code);

  return (
    <div className="notice error" role="alert">
      <p>{errorMessage(error)}</p>
      {showDetail && <p className="muted">{error.detail}</p>}
      {onRetry && (
        <button type="button" className="button" onClick={onRetry}>
          {retryLabel}
        </button>
      )}
    </div>
  );
}
