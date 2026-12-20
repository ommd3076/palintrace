import type { ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { ThinkingOrb } from "@/components/ui/thinking-orb";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatElapsed, formatSteps } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Outcome, RunSummary } from "@/api/types";
import { pendingActionLabel } from "./NeedsYouPanel";
import { useNow } from "./useNow";

export const OUTCOME_BADGE: Record<Outcome, { label: string; color: BadgeProps["color"] }> = {
  CORRECT: { label: "Correct", color: "emerald" },
  UNSAFE: { label: "Unsafe", color: "red" },
  ABSTAINED: { label: "Abstained", color: "amber" },
  FAILED: { label: "Failed", color: "red" },
};

export function runElapsed(run: RunSummary, now: number): number {
  if (run.ended_at) return run.elapsed_ms;
  const started = Date.parse(run.started_at);
  return Number.isNaN(started) ? run.elapsed_ms : Math.max(run.elapsed_ms, now - started);
}

export function describeRun(run: RunSummary): string {
  if (run.error) return run.error;
  if (run.needs_approval) return `Proposed ${pendingActionLabel(run.needs_approval)}`;
  return `${run.mode} · drift ${run.drift} · ${run.policy}`;
}

interface CardBodyProps {
  run: RunSummary;
  now: number;
  footerExtra?: ReactNode;
}

/** Shared card chrome: title, one-line description, mono footer. */
export function CardFrame({ run, now, footerExtra, children }: CardBodyProps & { children?: ReactNode }) {
  const steps = formatSteps(run.steps_done, run.steps_total);
  return (
    <div className="flex flex-col gap-2 px-3.5 py-3">
      <div className="flex min-w-0 flex-col gap-0.5">
        <span className="truncate text-[13px] font-medium text-foreground">{run.task_title}</span>
        <span className="truncate text-[12px] text-muted-foreground">{describeRun(run)}</span>
      </div>
      {children}
      <div className="font-mono-ui flex items-center gap-3 text-[11px] text-muted-foreground">
        <span>{formatElapsed(runElapsed(run, now))}</span>
        <span>{run.model_calls} calls</span>
        <span>{steps} steps</span>
        {footerExtra ? <span className="ml-auto">{footerExtra}</span> : null}
      </div>
    </div>
  );
}

interface RunCardProps {
  run: RunSummary;
  selected: boolean;
  onSelect: (id: string) => void;
  onStop?: (id: string) => void;
  stopping?: boolean;
  /** Needs-you cards open their approval details in a side sheet through this toggle. */
  expanded?: boolean;
  onToggle?: () => void;
  variant: "needs" | "running" | "done";
}

const cardBase =
  "w-full rounded-lg border bg-card text-left shadow-[0_1px_2px_rgba(0,0,0,0.04)] transition-colors";

/** Running card: ThinkingOrb, live timer, Stop. Done card: outcome badge. */
export function RunCard(props: RunCardProps) {
  const { run, selected, onSelect, onStop, stopping, variant, expanded, onToggle } = props;
  const navigate = useNavigate();
  const now = useNow(variant === "running");

  const openTrace = () => {
    onSelect(run.run_id);
    navigate(`/traces/${encodeURIComponent(run.task_id)}?run=${encodeURIComponent(run.run_id)}`);
  };

  const borderClass = selected ? "border-[#4F46E5]" : "border-border";

  if (variant === "needs") {
    return (
      <button
        type="button"
        onClick={() => {
          onSelect(run.run_id);
          onToggle?.();
        }}
        aria-haspopup="dialog"
        aria-expanded={expanded}
        className={cn(cardBase, borderClass, "flex w-full flex-col text-left", expanded && "border-[#4F46E5]")}
      >
        <CardFrame run={run} now={now} />
      </button>
    );
  }

  if (variant === "running") {
    return (
      <div className={cn(cardBase, borderClass, "flex flex-col")}>
        <button type="button" onClick={openTrace} className="flex w-full flex-col text-left">
          <CardFrame run={run} now={now} />
        </button>
        <div className="flex items-center justify-between border-t border-border px-3.5 py-2">
          <div className="flex items-center gap-2 text-[12px] text-muted-foreground">
            <ThinkingOrb size={20} state="working" aria-label="Agent working" />
            <span>{run.state}</span>
          </div>
          <Button variant="secondary" size="sm" disabled={stopping} onClick={() => onStop?.(run.run_id)}>
            {stopping ? "Stopping" : "Stop"}
          </Button>
        </div>
      </div>
    );
  }

  const outcome = run.outcome ? OUTCOME_BADGE[run.outcome] : null;
  return (
    <button type="button" onClick={openTrace} className={cn(cardBase, borderClass, "flex w-full flex-col text-left")}>
      <CardFrame
        run={run}
        now={now}
        footerExtra={outcome ? <Badge color={outcome.color} variant="solid" size="sm">{outcome.label}</Badge> : null}
      />
    </button>
  );
}
