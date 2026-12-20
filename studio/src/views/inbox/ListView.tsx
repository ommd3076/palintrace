import { useNavigate } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableEmpty, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatElapsed, formatSteps } from "@/lib/format";
import type { RunSummary } from "@/api/types";
import { OUTCOME_BADGE, runElapsed } from "./RunCard";
import { useNow } from "./useNow";

interface ListViewProps {
  rows: RunSummary[];
  onSelect: (id: string) => void;
}

function stateLabel(run: RunSummary): string {
  if (run.state === "ABSTAIN") return "Needs you";
  if (run.state === "COLD" || run.state === "REPLAY" || run.state === "DEOPT") return "Running";
  return "Done";
}

export function ListView({ rows, onSelect }: ListViewProps) {
  const navigate = useNavigate();
  const now = useNow(rows.some((r) => !r.ended_at));

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Task</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Outcome</TableHead>
          <TableHead>Elapsed</TableHead>
          <TableHead>Calls</TableHead>
          <TableHead>Steps</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.length === 0 ? (
          <TableEmpty columns={6} title="No runs" description="Dispatch a task above to start one." />
        ) : (
          rows.map((run) => {
            const outcome = run.outcome ? OUTCOME_BADGE[run.outcome] : null;
            return (
              <TableRow
                key={run.run_id}
                onClick={() => {
                  onSelect(run.run_id);
                  navigate(`/traces/${encodeURIComponent(run.task_id)}?run=${encodeURIComponent(run.run_id)}`);
                }}
                className="cursor-pointer"
              >
                <TableCell>{run.task_title}</TableCell>
                <TableCell>{stateLabel(run)}</TableCell>
                <TableCell>{outcome ? <Badge color={outcome.color} variant="solid" size="sm">{outcome.label}</Badge> : "-"}</TableCell>
                <TableCell className="font-mono-ui">{formatElapsed(runElapsed(run, now))}</TableCell>
                <TableCell className="font-mono-ui">{run.model_calls}</TableCell>
                <TableCell className="font-mono-ui">{formatSteps(run.steps_done, run.steps_total)}</TableCell>
              </TableRow>
            );
          })
        )}
      </TableBody>
    </Table>
  );
}
