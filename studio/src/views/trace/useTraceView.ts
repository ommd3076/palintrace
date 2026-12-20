import { useEffect, useMemo, useState } from "react";
import { getRun, getTrace } from "@/api/client";
import { useRuns } from "@/api/store";
import type { RunDetail, RunSummary, Trace } from "@/api/types";

export interface TraceView {
  trace: Trace | null;
  traceError: string | null;
  taskRuns: RunSummary[];
  run: RunSummary | null;
  detail: RunDetail | null;
}

/**
 * Loads the recorded trace for a task, the runs of that task from the live store, and the
 * selected run's events. The selected run's detail is refetched whenever its progress changes.
 */
export function useTraceView(taskId: string, requestedRunId: string | null): TraceView {
  const runs = useRuns();
  const [trace, setTrace] = useState<Trace | null>(null);
  const [traceError, setTraceError] = useState<string | null>(null);
  const [detail, setDetail] = useState<RunDetail | null>(null);

  const taskRuns = useMemo(
    () =>
      Object.values(runs)
        .filter((r) => r.task_id === taskId)
        .sort((a, b) => b.started_at.localeCompare(a.started_at)),
    [runs, taskId],
  );

  const runId = requestedRunId ?? taskRuns[0]?.run_id ?? null;
  const run = runId ? (runs[runId] ?? null) : null;

  useEffect(() => {
    let cancelled = false;
    setTrace(null);
    getTrace(taskId)
      .then((t) => {
        if (!cancelled) {
          setTrace(t);
          setTraceError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setTrace(null);
          setTraceError(err instanceof Error ? err.message : "Trace could not be loaded");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [taskId]);

  const progress = run ? `${run.state}:${run.steps_done}:${run.model_calls}:${run.ended_at ?? ""}` : "";

  useEffect(() => {
    if (!runId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    getRun(runId)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      });
    return () => {
      cancelled = true;
    };
    // progress captures the run fields that change while a run advances.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, progress]);

  return {
    trace: trace ?? detail?.trace ?? null,
    traceError,
    taskRuns,
    run,
    detail: detail && detail.run_id === runId ? detail : null,
  };
}
