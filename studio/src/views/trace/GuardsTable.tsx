import { Table, TableBody, TableCell, TableEmpty, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { Guard, GuardResult, Step } from "@/api/types";
import { findGuardResult } from "@/lib/trace-view";

interface GuardsTableProps {
  step: Step | null;
  stepIndex: number;
  /** Guard results recorded for this step index, across the selected run's events. */
  results: GuardResult[];
  hasRun: boolean;
}

const RESULT_GLYPH = (result: boolean | null | undefined, hasRun: boolean) => {
  if (!hasRun || result === undefined) return { glyph: "–", className: "text-muted-foreground" };
  if (result === null) return { glyph: "?", className: "text-[#D97706]" };
  return result
    ? { glyph: "✓", className: "text-[#059669]" }
    : { glyph: "✗", className: "text-[#DC2626]" };
};

function GuardTable({
  title,
  phase,
  guards,
  results,
  hasRun,
}: {
  title: string;
  phase: "pre" | "post";
  guards: Guard[];
  results: GuardResult[];
  hasRun: boolean;
}) {
  return (
    <section className="flex min-w-0 flex-col gap-2">
      <h3 className="text-[12px] font-medium text-muted-foreground">{title}</h3>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Kind</TableHead>
            <TableHead>Target</TableHead>
            <TableHead>Expected</TableHead>
            <TableHead>Observed</TableHead>
            <TableHead>Result</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {guards.length === 0 ? (
            <TableEmpty columns={5} title="No guards" description="This step records no guards in this phase." />
          ) : (
            guards.map((g, i) => {
              const match = findGuardResult(results, phase, g);
              const r = RESULT_GLYPH(match ? match.result : undefined, hasRun);
              return (
                <TableRow key={`${phase}-${i}`} index={i}>
                  <TableCell className="text-[12px]">{g.kind}</TableCell>
                  <TableCell className="font-mono-ui text-[12px]">{g.target}</TableCell>
                  <TableCell className="font-mono-ui text-[12px]">{g.expected}</TableCell>
                  <TableCell className="font-mono-ui text-[12px]">{match?.observed ?? "–"}</TableCell>
                  <TableCell className={`font-mono-ui text-[13px] ${r.className}`} aria-label={r.glyph}>
                    {r.glyph}
                  </TableCell>
                </TableRow>
              );
            })
          )}
        </TableBody>
      </Table>
    </section>
  );
}

/** Pre-guards and post-guards for one step, side by side, with results from the selected run. */
export function GuardsTable({ step, stepIndex, results, hasRun }: GuardsTableProps) {
  if (!step) {
    return <p className="text-[13px] text-muted-foreground">Select a step to see its guards.</p>;
  }
  return (
    <div className="flex flex-col gap-3">
      <p className="text-[12px] text-muted-foreground">
        Step <span className="font-mono-ui text-foreground">{stepIndex + 1}</span> guards
        {hasRun ? "" : " · select a run to see results"}
      </p>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <GuardTable title="Pre-guards" phase="pre" guards={step.pre} results={results} hasRun={hasRun} />
        <GuardTable title="Post-guards" phase="post" guards={step.post} results={results} hasRun={hasRun} />
      </div>
    </div>
  );
}
