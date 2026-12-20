import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listTasks, listTraces } from "@/api/client";
import { startTask } from "@/api/actions";
import { useDrift, useUpsertRun } from "@/api/store";
import type { TaskInfo, TraceInfo } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState } from "@/components/shell/EmptyState";
import { PageHeader } from "@/components/shell/PageHeader";
import { relativeTime } from "@/lib/trace-view";
import { useNow } from "./inbox/useNow";

export function Traces() {
  const navigate = useNavigate();
  const [drift] = useDrift();
  const upsert = useUpsertRun();
  const now = useNow(false);
  const [traces, setTraces] = useState<TraceInfo[] | null>(null);
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([listTraces(), listTasks()])
      .then(([t, all]) => {
        setTraces(t);
        setTasks(all);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Could not load traces"));
  }, []);

  const titles = useMemo(() => new Map(tasks.map((t) => [t.task_id, t.title])), [tasks]);
  const missing = useMemo(() => {
    const recorded = new Set((traces ?? []).map((t) => t.task_id));
    return tasks.filter((t) => !recorded.has(t.task_id));
  }, [tasks, traces]);

  const runCold = async (taskId: string) => {
    setBusy(taskId);
    setError(null);
    try {
      const run = await startTask(taskId, "cold", drift);
      upsert(run);
      navigate(`/traces/${encodeURIComponent(taskId)}?run=${encodeURIComponent(run.run_id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the run");
    } finally {
      setBusy(null);
    }
  };

  const header = (
    <Button variant="primary" size="sm" disabled={missing.length === 0 || busy !== null} onClick={() => runCold(missing[0].task_id)}>
      {missing.length > 0 ? `Run cold: ${missing[0].title}` : "Run cold"}
    </Button>
  );

  return (
    <>
      <PageHeader
        title="Traces"
        description="Recorded cold runs, one per task. Open one to inspect its steps and guards."
        actions={header}
      />

      {error ? (
        <p role="alert" className="pb-4 text-[13px] text-[#DC2626]">
          {error}
        </p>
      ) : null}

      <div className="flex flex-col gap-6">
        {traces === null ? (
          <p className="text-[13px] text-muted-foreground">Loading traces</p>
        ) : traces.length === 0 ? (
          <EmptyState
            title="No traces recorded yet"
            description="Run a task cold below to record its first trace. Replays are checked against it."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Task</TableHead>
                <TableHead>Title</TableHead>
                <TableHead>Steps</TableHead>
                <TableHead>Irreversible</TableHead>
                <TableHead>Recorded</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {traces.map((t, index) => (
                <TableRow key={t.task_id} index={index}>
                  <TableCell>
                    <Link
                      to={`/traces/${encodeURIComponent(t.task_id)}`}
                      className="font-mono-ui rounded-[4px] text-[12px] text-foreground underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40"
                    >
                      {t.task_id}
                    </Link>
                  </TableCell>
                  <TableCell>{titles.get(t.task_id) ?? "-"}</TableCell>
                  <TableCell className="font-mono-ui">{t.steps}</TableCell>
                  <TableCell className="font-mono-ui">{t.irreversible_steps}</TableCell>
                  <TableCell className="text-muted-foreground">{relativeTime(t.created_at, now)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}

        {tasks.length > 0 && missing.length > 0 ? (
          <section className="flex flex-col gap-2">
            <h2 className="text-[12px] font-medium text-muted-foreground">Tasks without a trace</h2>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Task</TableHead>
                  <TableHead>Goal</TableHead>
                  <TableHead aria-label="Actions" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {missing.map((t, index) => (
                  <TableRow key={t.task_id} index={index}>
                    <TableCell className="font-mono-ui text-[12px]">{t.task_id}</TableCell>
                    <TableCell>{t.title}</TableCell>
                    <TableCell className="text-right">
                      <Button variant="secondary" size="sm" disabled={busy !== null} onClick={() => runCold(t.task_id)}>
                        {busy === t.task_id ? "Starting" : "Run cold"}
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </section>
        ) : null}
      </div>
    </>
  );
}
