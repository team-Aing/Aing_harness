import { type ApiError, errorMessage } from "@/lib/api";

// These messages already say everything the server does.
const SELF_EXPLAINED = ["base_changed", "preview_changed", "empty_repository", "no_write_access"];

export function ErrorNotice({
  error,
  onRetry,
  retryLabel = "다시 시도",
}: {
  error: ApiError;
  onRetry?: () => void;
  retryLabel?: string;
}) {
  // The server names the file, folder, or item in English.
  const showDetail =
    (error.status === 400 || error.status === 409) &&
    error.detail !== "" &&
    !SELF_EXPLAINED.includes(error.code);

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
