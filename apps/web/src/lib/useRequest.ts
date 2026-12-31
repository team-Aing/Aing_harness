import { useEffect, useEffectEvent, useState } from "react";
import { type ApiError, toApiError } from "./api";

type Settled<T> = { key: string; data?: T; error?: ApiError };

// Only the response for the current key is kept; older ones are ignored.
export function useRequest<T>(key: string, run: () => Promise<T>) {
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState<Settled<T> | null>(null);
  const current = `${attempt}:${key}`;
  const start = useEffectEvent(run);

  useEffect(() => {
    let live = true;
    start().then(
      (data) => live && setSettled({ key: current, data }),
      (error) => live && setSettled({ key: current, error: toApiError(error) }),
    );
    return () => {
      live = false;
    };
  }, [current]);

  const fresh = settled?.key === current ? settled : null;
  return {
    loading: fresh === null,
    data: fresh?.data,
    error: fresh?.error,
    retry: () => setAttempt((n) => n + 1),
  };
}
