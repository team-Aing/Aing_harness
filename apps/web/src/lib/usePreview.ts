import { useRef, useState } from "react";
import { api, type ApiError, toApiError } from "./api";
import type {
  Choice,
  FileStatus,
  PreviewRequest,
  PreviewResponse,
  PrRequest,
  PrResponse,
} from "./types";

type Result = { key: string; request: PreviewRequest; data: PreviewResponse };
type Pr = { sending: boolean; data?: PrResponse; error?: ApiError };

export function usePreview(request: PreviewRequest) {
  const key = JSON.stringify(request);
  const [result, setResult] = useState<Result | null>(null);
  const [choices, setChoices] = useState<Record<string, Choice>>({});
  // Files stay in the group they first appeared in, so a choice does not move them.
  const [groups, setGroups] = useState<Record<string, FileStatus>>({});
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [pr, setPr] = useState<Pr>({ sending: false });
  const latest = useRef(0);
  const sending = useRef(false);

  async function load(next: Record<string, Choice>) {
    const id = ++latest.current;
    const body = { ...request, conflict_choices: next };
    setChoices(next);
    setPending(true);
    setError(null);
    if (!sending.current) setPr({ sending: false });
    try {
      const data = await api<PreviewResponse>("/preview", { body });
      if (id !== latest.current) return;
      setResult({ key, request: body, data });
      if (Object.keys(next).length === 0)
        setGroups(Object.fromEntries(data.files.map((file) => [file.path, file.status])));
    } catch (caught) {
      if (id !== latest.current) return;
      setError(toApiError(caught));
    }
    setPending(false);
  }

  const stale = result !== null && result.key !== key;

  return {
    data: result?.data,
    choices,
    groups,
    pending,
    error,
    stale,
    pr,
    // Reuses a preview that still matches the selection.
    open() {
      if (result && !stale && !error) return;
      if (stale) setResult(null);
      void load({});
    },
    refresh() {
      setResult(null);
      void load({});
    },
    retry: () => void load(choices),
    choose: (path: string, choice: Choice) => void load({ ...choices, [path]: choice }),
    async createPr() {
      if (!result || stale || pending || sending.current) return;
      sending.current = true;
      setPr({ sending: true });
      const body: PrRequest = {
        ...result.request,
        base_sha: result.data.base_sha,
        preview_digest: result.data.preview_digest,
      };
      try {
        setPr({ sending: false, data: await api<PrResponse>("/pr", { body }) });
      } catch (caught) {
        setPr({ sending: false, error: toApiError(caught) });
      }
      sending.current = false;
    },
  };
}

export type Preview = ReturnType<typeof usePreview>;

// No answer arrived, so the pull request may exist.
export const isUnknownResult = (error?: ApiError) => error?.status === 0;

// The same preview must not be submitted again.
export const needsNewPreview = (error?: ApiError) =>
  error?.code === "base_changed" || error?.code === "preview_changed" || isUnknownResult(error);
