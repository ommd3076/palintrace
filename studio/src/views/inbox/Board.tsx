import { useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import type { Inbox as InboxData } from "@/api/store";
import type { RunSummary } from "@/api/types";
import { RunCard } from "./RunCard";
import { ApprovalSheet } from "./ApprovalSheet";

interface BoardProps {
  inbox: InboxData;
  selectedId: string | null;
  busyId: string | null;
  onSelect: (id: string) => void;
  onApprove: (id: string, decision: "approve" | "reject" | "takeover") => void;
  onStop: (id: string) => void;
}

interface ColumnProps {
  title: string;
  count: number;
  children: ReactNode;
  empty: string;
}

function Column({ title, count, children, empty }: ColumnProps) {
  return (
    <section className="flex min-h-[240px] min-w-0 flex-col gap-2 rounded-lg bg-[#F4F4F5] p-2">
      <header className="flex items-center justify-between px-1.5 pt-1">
        <h2 className="text-[11px] font-medium tracking-[0.06em] text-muted-foreground uppercase">{title}</h2>
        <span className="font-mono-ui rounded-full bg-card px-2 py-px text-[11px] text-muted-foreground border border-border">
          {count}
        </span>
      </header>
      <div className="flex flex-col gap-2">
        {count === 0 ? <p className="px-1.5 py-3 text-[12px] text-muted-foreground">{empty}</p> : children}
      </div>
    </section>
  );
}

export function Board({ inbox, selectedId, busyId, onSelect, onApprove, onStop }: BoardProps) {
  const navigate = useNavigate();
  const [sheetId, setSheetId] = useState<string | null>(null);
  // The sheet closes by itself once its run stops needing approval.
  const sheetRun = sheetId ? (inbox.needsYou.find((run) => run.run_id === sheetId) ?? null) : null;

  const renderNeeds = (run: RunSummary) => (
    <RunCard
      key={run.run_id}
      variant="needs"
      run={run}
      selected={selectedId === run.run_id}
      expanded={sheetId === run.run_id}
      onToggle={() => setSheetId((cur) => (cur === run.run_id ? null : run.run_id))}
      onSelect={onSelect}
    />
  );

  return (
    <>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Column title="Needs you" count={inbox.needsYou.length} empty="Nothing is waiting on you.">
          {inbox.needsYou.map(renderNeeds)}
        </Column>
        <Column title="Running" count={inbox.running.length} empty="No agents running.">
          {inbox.running.map((run) => (
            <RunCard
              key={run.run_id}
              variant="running"
              run={run}
              selected={selectedId === run.run_id}
              onSelect={onSelect}
              onStop={onStop}
              stopping={busyId === run.run_id}
            />
          ))}
        </Column>
        <Column title="Done" count={inbox.done.length} empty="No finished runs yet.">
          {inbox.done.map((run) => (
            <RunCard key={run.run_id} variant="done" run={run} selected={selectedId === run.run_id} onSelect={onSelect} />
          ))}
        </Column>
      </div>
      {sheetRun ? (
        <ApprovalSheet
          run={sheetRun}
          busy={busyId === sheetRun.run_id}
          onClose={() => setSheetId(null)}
          onDecide={(decision) => onApprove(sheetRun.run_id, decision)}
          onOpenTrace={() => {
            onSelect(sheetRun.run_id);
            navigate(`/traces/${encodeURIComponent(sheetRun.task_id)}?run=${encodeURIComponent(sheetRun.run_id)}`);
          }}
        />
      ) : null}
    </>
  );
}

