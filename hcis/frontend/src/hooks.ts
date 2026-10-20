import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./types";

export interface AsyncState<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
  setData: (t: T) => void;
}

/** Minimal data-fetching hook: no cache library, explicit loading/error, reloadable. */
export function useResource<T>(loader: () => Promise<T>, deps: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const seq = useRef(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  const run = useCallback(() => {
    const my = ++seq.current;
    setLoading(true);
    setError(null);
    loaderRef
      .current()
      .then((d) => { if (my === seq.current) { setData(d); setLoading(false); } })
      .catch((e: unknown) => {
        if (my !== seq.current) return;
        setError(e instanceof ApiError ? e : new ApiError("UNKNOWN", String((e as Error)?.message ?? e)));
        setLoading(false);
      });
  }, []);

  useEffect(() => { run(); }, [run, ...deps]);
  return { data, error, loading, reload: run, setData };
}

export function usePoll<T>(loader: () => Promise<T>, ms: number, active: boolean, deps: unknown[] = []): AsyncState<T> {
  const state = useResource(loader, deps);
  const ref = useRef(state.reload);
  ref.current = state.reload;
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => ref.current(), ms);
    return () => clearInterval(id);
  }, [active, ms]);
  return state;
}
