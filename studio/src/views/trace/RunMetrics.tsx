import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import type { RunSummary } from "@/api/types";
import { OUTCOME_LABEL, STATE_BADGE } from "@/lib/trace-view";

interface RunMetricsProps {
  run: RunSummary | null;
}

function Metric({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <span className="text-[11px] text-muted-foreground">{label}</span>
      <span className="font-mono-ui text-[13px] text-foreground">{children}</span>
    </div>
  );
}

export function RunMetrics({ run }: RunMetricsProps) {
  if (!run) {
    return <p className="text-[13px] text-muted-foreground">No run selected for this task yet.</p>;
  }
  const state = STATE_BADGE[run.state];
  const outcome = run.outcome ? OUTCOME_LABEL[run.outcome] : null;
  return (
    <div className="flex flex-wrap items-end gap-x-8 gap-y-3 rounded-lg border border-border bg-card px-4 py-3">
      <div className="flex flex-col gap-1">
        <span className="text-[11px] text-muted-foreground">State</span>
        <Badge color={state.color} variant="solid" size="sm">
          {state.label}
        </Badge>
      </div>
      <div className="flex flex-col gap-1">
        <span className="text-[11px] text-muted-foreground">Outcome</span>
        {outcome ? (
          <Badge color={outcome.color} variant="solid" size="sm">
            {outcome.label}
          </Badge>
        ) : (
          <span className="font-mono-ui text-[13px] text-muted-foreground">–</span>
        )}
      </div>
      <Metric label="Model calls">{run.model_calls}</Metric>
      <Metric label="Tokens">{run.tokens}</Metric>
      <Metric label="Replayed steps">{run.replayed_steps}</Metric>
      <Metric label="Elapsed">{`${run.elapsed_ms} ms`}</Metric>
    </div>
  );
}
