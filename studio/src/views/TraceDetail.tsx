import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { listTasks } from "@/api/client";
import { startTask } from "@/api/actions";
import { useDrift, useUpsertRun } from "@/api/store";
import type { Mode, TaskInfo } from "@/api/types";
import { Button } from "@/components/ui/button";
import { CodeBlock } from "@/components/ui/code-block";
import { Select, SelectContent, SelectItem, SelectTrigger } from "@/components/ui/select";
import { EmptyState } from "@/components/shell/EmptyState";
import { PageHeader } from "@/components/shell/PageHeader";
import { BranchTimeline } from "./trace/BranchTimeline";
import { GuardsTable } from "./trace/GuardsTable";
import { RunMetrics } from "./trace/RunMetrics";
import { StepList } from "./trace/StepList";
import { useTraceView } from "./trace/useTraceView";
import { formatTime } from "@/lib/format";
import { actionLabel, guardResultsForStep } from "@/lib/trace-view";

export function TraceDetail() {
  const { taskId: rawTaskId = "" } = useParams();
  const taskId = decodeURIComponent(rawTaskId);
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [drift] = useDrift();
  const upsert = useUpsertRun();
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [activeIndex, setActiveIndex] = useState<number | null>(0);
  const [busy, setBusy] = useState<Mode | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const requestedRun = searchParams.get("run");
  const view = useTraceView(taskId, requestedRun);
  const { trace, run, detail, taskRuns } = view;
  const task = tasks.find((t) => t.task_id === taskId);

  useEffect(() => {
    listTasks()
      .then(setTasks)
      .catch(() => setTasks([]));
  }, []);

  useEffect(() => {
    setActiveIndex(0);
  }, [taskId]);

  const stepCount = trace?.steps.length ?? 0;
  const safeIndex = activeIndex !== null && activeIndex < stepCount ? activeIndex : null;
  const selectedStep = trace && safeIndex !== null ? trace.steps[safeIndex] : null;
  const stepResults = useMemo(
    () => (detail && safeIndex !== null ? guardResultsForStep(detail.events, safeIndex) : []),
    [detail, safeIndex],
  );
  const replayedCount = run && run.mode !== "cold" ? run.replayed_steps : 0;

  const launch = async (mode: Mode) => {
    setBusy(mode);
    setActionError(null);
    try {
      const started = await startTask(taskId, mode, drift);
      upsert(started);
      navigate(`/traces/${encodeURIComponent(taskId)}?run=${encodeURIComponent(started.run_id)}`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not start the run");
    } finally {
      setBusy(null);
    }
  };

  const copyJson = async () => {
    if (!trace) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(trace, null, 2));
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setActionError("Clipboard is not available in this context");
    }
  };

  const selectRun = (id: string) => setSearchParams({ run: id });

  const title = task?.title ?? taskId;
  const actions = (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="primary" size="sm" disabled={busy !== null || !trace} onClick={() => launch("warm_guarded")}>
        {busy === "warm_guarded" ? "Starting" : "Replay guarded"}
      </Button>
      <Button variant="secondary" size="sm" disabled={busy !== null || !trace} onClick={() => launch("warm_unguarded")}>
        {busy === "warm_unguarded" ? "Starting" : "Replay unguarded"}
      </Button>
      <Button variant="secondary" size="sm" disabled={busy !== null} onClick={() => launch("cold")}>
        {busy === "cold" ? "Starting" : "Run cold"}
      </Button>
    </div>
  );

  return (
    <>
      <PageHeader title={title} description={task?.goal ?? "Branching trace timeline."} actions={actions} />

      {actionError ? (
        <p role="alert" className="pb-4 text-[13px] text-[#DC2626]">
          {actionError}
        </p>
      ) : null}

      {!trace ? (
        <EmptyState
          title={view.traceError ? "No trace recorded for this task" : "Loading trace"}
          description={
            view.traceError
              ? "Run it cold to record a trace, then replay it guarded to compare against the cold run."
              : "Reading the recorded trace from the backend."
          }
        />
      ) : (
        <div className="flex flex-col gap-5">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <RunMetrics run={run} />
            <div className="flex min-w-[260px] flex-col gap-1 text-[12px] text-muted-foreground">
              Run to inspect
              {taskRuns.length > 0 ? (
                <Select value={run?.run_id ?? ""} onValueChange={selectRun}>
                  <SelectTrigger />
                  <SelectContent>
                    {taskRuns.map((r, index) => (
                      <SelectItem key={r.run_id} index={index} value={r.run_id}>
                        {`${formatTime(r.started_at)} · ${r.mode} · ${r.state}`}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <span className="text-[13px] text-muted-foreground">
                  No runs yet. Replay or run this task to create one.
                </span>
              )}
            </div>
          </div>

          <BranchTimeline
            trace={trace}
            run={run}
            detail={detail}
            activeIndex={safeIndex}
            onSelectStep={setActiveIndex}
          />

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
            <div className="flex flex-col gap-2">
              <h2 className="text-[12px] font-medium text-muted-foreground">Steps</h2>
              <StepList
                steps={trace.steps}
                activeIndex={safeIndex}
                replayedCount={replayedCount}
                onSelect={setActiveIndex}
              />
            </div>

            <div className="flex min-w-0 flex-col gap-5">
              <section className="flex flex-col gap-2 rounded-lg border border-border bg-card p-4">
                <div className="flex items-baseline justify-between gap-3">
                  <h2 className="text-[13px] font-medium text-foreground">
                    {selectedStep ? `Step ${safeIndex! + 1}` : "No step selected"}
                  </h2>
                  {selectedStep ? (
                    <span className="font-mono-ui truncate text-[12px] text-muted-foreground">
                      {actionLabel(selectedStep.action)}
                    </span>
                  ) : null}
                </div>
                <GuardsTable
                  step={selectedStep}
                  stepIndex={safeIndex ?? 0}
                  results={stepResults}
                  hasRun={detail !== null}
                />
              </section>

              <section className="flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <h2 className="text-[12px] font-medium text-muted-foreground">Trace JSON</h2>
                  <Button variant="secondary" size="sm" onClick={copyJson}>
                    {copied ? "Copied" : "Copy Trace JSON"}
                  </Button>
                </div>
                <CodeBlock code={JSON.stringify(trace, null, 2)} language="json" maxHeight={360} hideHeader />
              </section>
            </div>
          </div>
        </div>
      )}
      {!trace && view.traceError ? (
        <div className="pt-4">
          <Link to="/traces" className="text-[13px] text-[#4F46E5] underline-offset-2 hover:underline">
            Back to traces
          </Link>
        </div>
      ) : null}
    </>
  );
}
