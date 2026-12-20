import { AskUserQuestions, type AskUserAnswer, type AskUserQuestion } from "@/components/ui/ask-user-questions";
import type { ApprovalRequest, GuardResult } from "@/api/types";

const DECISIONS: { id: "approve" | "reject" | "takeover"; title: string; description: string }[] = [
  { id: "approve", title: "Approve", description: "Run the pending action and continue." },
  { id: "reject", title: "Reject", description: "Skip this action and abort the run." },
  { id: "takeover", title: "Take over", description: "Stop the agent and hand control to you." },
];

const QUESTION: AskUserQuestion = {
  id: "decision",
  title: "Allow this action?",
  options: DECISIONS.map((d) => ({ id: d.id, title: d.title, description: d.description })),
  nextLabel: "Confirm",
};

const PROPOSED = /proposed: (\w+) "([^"]*)"(?: \(\w+ (e\d+)\))?/;
const PROPOSAL_SEPARATOR = " — proposed: ";

/** What the agent wants to do, e.g. `click e18 · "Confirm"`. Falls back to the raw action. */
export function pendingActionLabel(req: ApprovalRequest): string {
  const match = PROPOSED.exec(req.reason);
  if (match) {
    const [, type, name, ref] = match;
    return ref ? `${type} ${ref} · "${name}"` : `${type} "${name}"`;
  }
  const { type, target, value } = req.action;
  return value ? `${type} ${target} "${value}"` : `${type} ${target}`;
}

/** Why the run stopped, without the proposal clause that the action chip already shows. */
export function approvalCause(req: ApprovalRequest): string {
  return req.reason.split(PROPOSAL_SEPARATOR)[0];
}

function ResultMark({ value }: { value: boolean | null }) {
  if (value === true) return <span className="text-[#059669]">✓</span>;
  if (value === false) return <span className="text-[#DC2626]">✗</span>;
  return <span className="text-muted-foreground">?</span>;
}

function GuardTable({ results }: { results: GuardResult[] }) {
  if (results.length === 0) {
    return <p className="text-[12px] text-muted-foreground">No guard results recorded for this step.</p>;
  }
  return (
    <table className="w-full table-fixed border-collapse text-[12px]">
      <colgroup>
        <col className="w-[84px]" />
        <col className="w-[36%]" />
        <col className="w-[24%]" />
        <col className="w-[24%]" />
        <col className="w-[44px]" />
      </colgroup>
      <thead>
        <tr className="border-b border-border text-left text-muted-foreground">
          <th className="py-1 pr-2 font-medium">Kind</th>
          <th className="py-1 pr-2 font-medium">Target</th>
          <th className="py-1 pr-2 font-medium">Expected</th>
          <th className="py-1 pr-2 font-medium">Observed</th>
          <th className="py-1 text-center font-medium">Result</th>
        </tr>
      </thead>
      <tbody>
        {results.map((r, i) => (
          <tr key={`${r.guard.kind}-${r.guard.target}-${i}`} className="border-b border-border/60 align-top">
            <td className="truncate py-1 pr-2 font-mono-ui" title={r.guard.kind}>
              {r.guard.kind}
            </td>
            <td className="truncate py-1 pr-2 font-mono-ui" title={r.guard.target}>
              {r.guard.target || "-"}
            </td>
            <td className="truncate py-1 pr-2 font-mono-ui" title={r.guard.expected}>
              {r.guard.expected || "-"}
            </td>
            <td className="truncate py-1 pr-2 font-mono-ui" title={r.observed ?? undefined}>
              {r.observed ?? "-"}
            </td>
            <td className="py-1 text-center font-mono-ui">
              <ResultMark value={r.result} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface NeedsYouPanelProps {
  request: ApprovalRequest;
  busy: boolean;
  onDecide: (decision: "approve" | "reject" | "takeover") => void;
}

export function NeedsYouPanel({ request, busy, onDecide }: NeedsYouPanelProps) {
  return (
    <div className="flex flex-col gap-3" aria-busy={busy}>
      <div className="flex flex-col gap-1">
        <span className="font-mono-ui rounded-[6px] bg-muted px-2 py-1 text-[12px] text-foreground">
          {pendingActionLabel(request)}
        </span>
        <p className="text-[12px] text-muted-foreground">{approvalCause(request)}</p>
      </div>
      <GuardTable results={request.failed_guards} />
      <AskUserQuestions
        questions={[QUESTION]}
        onComplete={(answers: Record<string, AskUserAnswer>) => {
          const choice = answers[QUESTION.id ?? "decision"]?.selectedIds[0];
          if (choice === "approve" || choice === "reject" || choice === "takeover") onDecide(choice);
        }}
      />
    </div>
  );
}
