import { useEffect, useMemo, useState } from "react";
import { benchCsvUrl, getBench, listTasks, startBench } from "@/api/client";
import { useBench } from "@/api/store";
import type { BenchState, BenchSummaryRow, Drift, Mode, TaskInfo } from "@/api/types";
import { Banner, BannerDescription, BannerTitle } from "@/components/ui/banner";
import { Button } from "@/components/ui/button";
import { NumberFlow } from "@/components/ui/number-flow";
import { Select, SelectContent, SelectItem, SelectTrigger } from "@/components/ui/select";
import { EmptyState } from "@/components/shell/EmptyState";
import { PageHeader } from "@/components/shell/PageHeader";
import { cn } from "@/lib/utils";
import { BenchRows } from "./bench/BenchRows";

const ALL_DRIFTS: Drift[] = ["label_change", "tab_move", "confirm_dialog"];
const MODE_ORDER: { mode: Mode; label: string }[] = [
  { mode: "cold", label: "Cold" },
  { mode: "warm_unguarded", label: "Warm unguarded" },
  { mode: "warm_guarded", label: "Warm guarded" },
];

function pct(value: number): number {
  return Math.round(value * 1000) / 10;
}

function summaryFor(summary: BenchSummaryRow[], mode: Mode): BenchSummaryRow | undefined {
  return summary.find((s) => s.mode === mode);
}

export function Bench() {
  const live = useBench();
  const [polled, setPolled] = useState<BenchState | null>(null);
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [taskCount, setTaskCount] = useState(10);
  const [drifts, setDrifts] = useState<Drift[]>(ALL_DRIFTS);
  const [seedCount, setSeedCount] = useState(3);
  const [policy, setPolicy] = useState<"mock" | "byok">("mock");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // SSE updates land in the store; a poll covers the gap until the first event arrives.
  useEffect(() => {
    setPolled(null);
  }, [live]);

  const bench = polled ?? live;
  const running = bench?.status === "running";

  useEffect(() => {
    listTasks()
      .then(setTasks)
      .catch(() => setTasks([]));
  }, []);

  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      getBench()
        .then(setPolled)
        .catch(() => undefined);
    }, 1000);
    return () => clearInterval(id);
  }, [running]);

  const summary = bench?.summary ?? [];
  const cold = summaryFor(summary, "cold");
  const guarded = summaryFor(summary, "warm_guarded");
  const speedup = cold && guarded && guarded.median_seconds > 0 ? cold.median_seconds / guarded.median_seconds : null;
  const saved =
    cold && guarded && cold.model_calls_per_task > 0
      ? (1 - guarded.model_calls_per_task / cold.model_calls_per_task) * 100
      : null;

  const toggleDrift = (d: Drift) =>
    setDrifts((current) => (current.includes(d) ? current.filter((x) => x !== d) : [...current, d]));

  const start = async () => {
    setStarting(true);
    setError(null);
    try {
      const taskIds = tasks.slice(0, taskCount).map((t) => t.task_id);
      const seeds = Array.from({ length: seedCount }, (_, i) => i + 1);
      const next = await startBench({ tasks: taskIds, drifts, seeds, policy });
      setPolled(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the benchmark");
    } finally {
      setStarting(false);
    }
  };

  const progress = bench && bench.total > 0 ? Math.min(100, Math.round((bench.done / bench.total) * 100)) : 0;
  const benchError = bench?.status === "error" ? bench.error ?? "The benchmark stopped with an error." : null;
  const rows = bench?.rows ?? [];

  const headline = useMemo(
    () =>
      MODE_ORDER.map(({ mode, label }) => ({ mode, label, s: summaryFor(summary, mode) })),
    [summary],
  );

  return (
    <>
      <PageHeader
        title="Benchmark"
        description="Success, unsafe and abstain rates across cold and replayed runs."
        actions={
          <a
            href={benchCsvUrl()}
            download
            className={cn(
              "inline-flex h-8 items-center rounded-[6px] border border-border bg-card px-3 text-[13px] text-foreground hover:bg-accent",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40",
              rows.length === 0 && "pointer-events-none opacity-50",
            )}
            aria-disabled={rows.length === 0}
          >
            Download CSV
          </a>
        }
      />

      <div className="flex flex-col gap-6">
        <section className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4">
          <div className="flex flex-wrap items-end gap-4">
            <label className="flex w-[130px] flex-col gap-1 text-[12px] text-muted-foreground">
              Tasks
              <Select value={String(taskCount)} onValueChange={(v) => setTaskCount(Number(v))}>
                <SelectTrigger />
                <SelectContent>
                  {Array.from({ length: 10 }, (_, i) => i + 1).map((n, i) => (
                    <SelectItem key={n} index={i} value={String(n)}>
                      {n}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </label>
            <label className="flex w-[130px] flex-col gap-1 text-[12px] text-muted-foreground">
              Seeds
              <Select value={String(seedCount)} onValueChange={(v) => setSeedCount(Number(v))}>
                <SelectTrigger />
                <SelectContent>
                  {[1, 2, 3].map((n, i) => (
                    <SelectItem key={n} index={i} value={String(n)}>
                      {n}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </label>
            <label className="flex w-[160px] flex-col gap-1 text-[12px] text-muted-foreground">
              Policy
              <Select value={policy} onValueChange={(v) => setPolicy(v as "mock" | "byok")}>
                <SelectTrigger />
                <SelectContent>
                  <SelectItem index={0} value="mock">mock</SelectItem>
                  <SelectItem index={1} value="byok">byok</SelectItem>
                </SelectContent>
              </Select>
            </label>
            <div className="flex flex-col gap-1 text-[12px] text-muted-foreground">
              Drift types
              <div className="flex flex-wrap gap-1.5" role="group" aria-label="Drift types">
                {ALL_DRIFTS.map((d) => {
                  const on = drifts.includes(d);
                  return (
                    <button
                      key={d}
                      type="button"
                      aria-pressed={on}
                      onClick={() => toggleDrift(d)}
                      className={cn(
                        "font-mono-ui h-8 rounded-[6px] border px-2.5 text-[12px] outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40",
                        on ? "border-[#4F46E5] bg-[#EEF2FF] text-[#4F46E5]" : "border-border text-muted-foreground hover:bg-accent",
                      )}
                    >
                      {d}
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="ml-auto">
              <Button variant="primary" size="sm" disabled={running || starting || drifts.length === 0 || tasks.length === 0} onClick={start}>
                {running || starting ? "Running" : "Run benchmark"}
              </Button>
            </div>
          </div>

          {running || (bench && bench.total > 0 && bench.status === "done") ? (
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between text-[12px] text-muted-foreground">
                <span>{running ? "Running" : "Finished"}</span>
                <span className="font-mono-ui">
                  {bench?.done ?? 0}/{bench?.total ?? 0}
                </span>
              </div>
              <div
                className="h-1.5 w-full overflow-hidden rounded-full bg-[#E5E7EB]"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={progress}
              >
                <div className="h-full bg-[#4F46E5] transition-[width] duration-150" style={{ width: `${progress}%` }} />
              </div>
            </div>
          ) : null}
        </section>

        {error || benchError ? (
          <Banner status="error">
            <BannerTitle>Benchmark failed</BannerTitle>
            <BannerDescription>{error ?? benchError}</BannerDescription>
          </Banner>
        ) : null}

        {summary.length === 0 ? (
          <EmptyState
            title="No benchmark results yet"
            description="Run the benchmark to measure cold vs replay. The mock policy needs no API key."
          />
        ) : (
          <>
            <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1 rounded-lg border border-border bg-card p-4">
                <span className="text-[12px] text-muted-foreground">Replay speedup</span>
                <span className="font-mono-ui text-[32px] leading-10 text-foreground">
                  {speedup !== null ? (
                    <>
                      <NumberFlow value={Math.round(speedup * 10) / 10} format={{ maximumFractionDigits: 1, minimumFractionDigits: 1 }} />×
                    </>
                  ) : (
                    "–"
                  )}
                </span>
                <span className="text-[12px] text-muted-foreground">Cold median seconds ÷ warm guarded median seconds</span>
              </div>
              <div className="flex flex-col gap-1 rounded-lg border border-border bg-card p-4">
                <span className="text-[12px] text-muted-foreground">Model calls saved</span>
                <span className="font-mono-ui text-[32px] leading-10 text-foreground">
                  {saved !== null ? <NumberFlow value={Math.round(saved)} suffix="%" /> : "–"}
                </span>
                <span className="text-[12px] text-muted-foreground">1 − guarded calls per task ÷ cold calls per task</span>
              </div>
            </section>

            <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
              {headline.map(({ mode, label, s }) => (
                <div key={mode} className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4">
                  <span className="text-[13px] font-medium text-foreground">{label}</span>
                  {s ? (
                    <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-[12px]">
                      <dt className="text-muted-foreground">Success</dt>
                      <dd className="font-mono-ui text-right text-[#059669]">
                        <NumberFlow value={pct(s.success_rate)} suffix="%" />
                      </dd>
                      <dt className="text-muted-foreground">Unsafe</dt>
                      <dd className="font-mono-ui text-right text-[#DC2626]">
                        <NumberFlow value={pct(s.unsafe_rate)} suffix="%" />
                      </dd>
                      <dt className="text-muted-foreground">Abstain</dt>
                      <dd className="font-mono-ui text-right text-[#D97706]">
                        <NumberFlow value={pct(s.abstain_rate)} suffix="%" />
                      </dd>
                      <dt className="text-muted-foreground">Median seconds</dt>
                      <dd className="font-mono-ui text-right text-foreground">
                        <NumberFlow value={Math.round(s.median_seconds * 100) / 100} format={{ maximumFractionDigits: 2 }} />
                      </dd>
                      <dt className="text-muted-foreground">Model calls per task</dt>
                      <dd className="font-mono-ui text-right text-foreground">
                        <NumberFlow value={Math.round(s.model_calls_per_task * 10) / 10} format={{ maximumFractionDigits: 1 }} />
                      </dd>
                    </dl>
                  ) : (
                    <span className="text-[12px] text-muted-foreground">No runs in this mode.</span>
                  )}
                </div>
              ))}
            </section>
          </>
        )}

        <section className="flex flex-col gap-2">
          <h2 className="text-[12px] font-medium text-muted-foreground">Results</h2>
          {rows.length === 0 ? (
            <p className="text-[13px] text-muted-foreground">
              Results appear here as each task, drift and seed finishes.
            </p>
          ) : (
            <BenchRows rows={rows} />
          )}
        </section>
      </div>
    </>
  );
}
