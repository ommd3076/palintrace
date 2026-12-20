import { useState, useCallback } from "react";
import { abortRun, approveRun, startRun, type StartRunInput } from "@/api/client";
import { useUpsertRun } from "@/api/store";
import type { RunSummary } from "@/api/types";

export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : "Request failed";
}

/** Mutations for inbox cards. Responses are written into the store immediately; SSE keeps it current. */
export function useRunActions() {
  const upsert = useUpsertRun();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = useCallback(
    async (id: string | null, fn: () => Promise<RunSummary>) => {
      setBusyId(id);
      setError(null);
      try {
        const updated = await fn();
        upsert(updated);
        return updated;
      } catch (err) {
        setError(errorMessage(err));
        return null;
      } finally {
        setBusyId(null);
      }
    },
    [upsert],
  );

  const dispatch = useCallback((input: StartRunInput) => run(null, () => startRun(input)), [run]);
  const approve = useCallback(
    (id: string, decision: "approve" | "reject" | "takeover") => run(id, () => approveRun(id, decision)),
    [run],
  );
  const abort = useCallback((id: string) => run(id, () => abortRun(id)), [run]);

  return { busyId, error, dispatch, approve, abort, clearError: () => setError(null) };
}
