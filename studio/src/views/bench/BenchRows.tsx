import { useMemo, useState } from "react";
import type { BenchRow, Drift, Mode, Outcome } from "@/api/types";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableEmpty, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { OUTCOME_LABEL } from "@/lib/trace-view";
import { cn } from "@/lib/utils";

type SortKey = keyof BenchRow;
type Direction = "asc" | "desc";

const COLUMNS: { key: SortKey; label: string; numeric?: boolean }[] = [
  { key: "task_id", label: "Task" },
  { key: "drift", label: "Drift" },
  { key: "mode", label: "Mode" },
  { key: "seed", label: "Seed", numeric: true },
  { key: "outcome", label: "Outcome" },
  { key: "final_state", label: "Final state" },
  { key: "model_calls", label: "Model calls", numeric: true },
  { key: "tokens", label: "Tokens", numeric: true },
  { key: "seconds", label: "Seconds", numeric: true },
  { key: "deopt_at", label: "Deopt at", numeric: true },
  { key: "replayed_steps", label: "Replayed", numeric: true },
];

const MODES: Mode[] = ["cold", "warm_unguarded", "warm_guarded"];
const DRIFTS: Drift[] = ["none", "label_change", "tab_move", "confirm_dialog"];
const OUTCOMES: Outcome[] = ["CORRECT", "UNSAFE", "ABSTAINED", "FAILED"];

function compare(a: BenchRow, b: BenchRow, key: SortKey): number {
  const av = a[key];
  const bv = b[key];
  if (av === null || av === undefined) return bv === null || bv === undefined ? 0 : 1;
  if (bv === null || bv === undefined) return -1;
  if (typeof av === "number" && typeof bv === "number") return av - bv;
  return String(av).localeCompare(String(bv));
}

interface BenchRowsProps {
  rows: BenchRow[];
}

export function BenchRows({ rows }: BenchRowsProps) {
  const [sort, setSort] = useState<{ key: SortKey; dir: Direction } | null>(null);
  const [mode, setMode] = useState<"all" | Mode>("all");
  const [drift, setDrift] = useState<"all" | Drift>("all");
  const [outcome, setOutcome] = useState<"all" | Outcome>("all");

  const visible = useMemo(() => {
    const filtered = rows.filter(
      (r) => (mode === "all" || r.mode === mode) && (drift === "all" || r.drift === drift) && (outcome === "all" || r.outcome === outcome),
    );
    if (!sort) return filtered;
    const sign = sort.dir === "asc" ? 1 : -1;
    return [...filtered].sort((a, b) => sign * compare(a, b, sort.key));
  }, [rows, sort, mode, drift, outcome]);

  const toggleSort = (key: SortKey) => {
    setSort((current) => {
      if (!current || current.key !== key) return { key, dir: "asc" };
      return { key, dir: current.dir === "asc" ? "desc" : "asc" };
    });
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex w-[180px] flex-col gap-1 text-[12px] text-muted-foreground">
          Mode
          <Select value={mode} onValueChange={(v) => setMode(v as "all" | Mode)}>
            <SelectTrigger />
            <SelectContent>
              <SelectItem index={0} value="all">All modes</SelectItem>
              {MODES.map((m, i) => (
                <SelectItem key={m} index={i + 1} value={m}>
                  {m}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <label className="flex w-[180px] flex-col gap-1 text-[12px] text-muted-foreground">
          Drift
          <Select value={drift} onValueChange={(v) => setDrift(v as "all" | Drift)}>
            <SelectTrigger />
            <SelectContent>
              <SelectItem index={0} value="all">All drifts</SelectItem>
              {DRIFTS.map((d, i) => (
                <SelectItem key={d} index={i + 1} value={d}>
                  {d}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <label className="flex w-[180px] flex-col gap-1 text-[12px] text-muted-foreground">
          Outcome
          <Select value={outcome} onValueChange={(v) => setOutcome(v as "all" | Outcome)}>
            <SelectTrigger />
            <SelectContent>
              <SelectItem index={0} value="all">All outcomes</SelectItem>
              {OUTCOMES.map((o, i) => (
                <SelectItem key={o} index={i + 1} value={o}>
                  {OUTCOME_LABEL[o].label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <span className="font-mono-ui pb-1.5 text-[12px] text-muted-foreground">
          {visible.length}/{rows.length} rows
        </span>
      </div>

      <Table>
        <TableHeader>
          <TableRow>
            {COLUMNS.map((c) => {
              const active = sort?.key === c.key;
              return (
                <TableHead key={c.key} aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
                  <button
                    type="button"
                    onClick={() => toggleSort(c.key)}
                    className={cn(
                      "rounded-[4px] text-left outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40",
                      c.numeric ? "ml-auto block text-right" : "",
                      active ? "text-foreground" : "",
                    )}
                  >
                    {c.label}
                    {active ? <span aria-hidden className="ml-1">{sort.dir === "asc" ? "↑" : "↓"}</span> : null}
                  </button>
                </TableHead>
              );
            })}
          </TableRow>
        </TableHeader>
        <TableBody>
          {visible.length === 0 ? (
            <TableEmpty
              columns={COLUMNS.length}
              title="No rows match"
              description="Clear a filter, or run the benchmark to produce rows."
            />
          ) : (
            visible.map((r, index) => {
              const outcomeBadge = OUTCOME_LABEL[r.outcome];
              return (
                <TableRow key={`${r.task_id}-${r.drift}-${r.mode}-${r.seed}`} index={index}>
                  <TableCell className="font-mono-ui text-[12px]">{r.task_id}</TableCell>
                  <TableCell className="font-mono-ui text-[12px]">{r.drift}</TableCell>
                  <TableCell className="font-mono-ui text-[12px]">{r.mode}</TableCell>
                  <TableCell className="font-mono-ui text-right text-[12px]">{r.seed}</TableCell>
                  <TableCell>
                    <Badge color={outcomeBadge.color} variant="solid" size="sm">
                      {outcomeBadge.label}
                    </Badge>
                  </TableCell>
                  <TableCell className="font-mono-ui text-[12px]">{r.final_state}</TableCell>
                  <TableCell className="font-mono-ui text-right text-[12px]">{r.model_calls}</TableCell>
                  <TableCell className="font-mono-ui text-right text-[12px]">{r.tokens}</TableCell>
                  <TableCell className="font-mono-ui text-right text-[12px]">{r.seconds.toFixed(2)}</TableCell>
                  <TableCell className="font-mono-ui text-right text-[12px]">{r.deopt_at ?? "–"}</TableCell>
                  <TableCell className="font-mono-ui text-right text-[12px]">{r.replayed_steps}</TableCell>
                </TableRow>
              );
            })
          )}
        </TableBody>
      </Table>
    </div>
  );
}
