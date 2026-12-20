import { useState, type KeyboardEvent } from "react";
import type { Action, RunDetail, RunSummary, Trace } from "@/api/types";
import { actionLabel } from "@/lib/trace-view";
import "./timeline.css";

interface BranchTimelineProps {
  trace: Trace;
  run: RunSummary | null;
  detail: RunDetail | null;
  activeIndex: number | null;
  onSelectStep: (index: number) => void;
}

const X0 = 48;
const DX = 64;
const Y_MAIN = 84;
const Y_BRANCH = 36;
const HEIGHT = 120;
const MIN_WIDTH = 640;

const TRACK = "#D1D5DB";
const INDIGO = "#4F46E5";
const EMERALD = "#059669";
const AMBER = "#D97706";
const RED = "#DC2626";
const PENDING = "#9CA3AF";

interface BranchNode {
  index: number;
  action: Action | null;
}

function branchNodes(detail: RunDetail | null, deoptAt: number | null): BranchNode[] {
  if (!detail || deoptAt === null) return [];
  const seen = new Map<number, BranchNode>();
  for (const ev of detail.events) {
    if (!ev.model_call || ev.step_index < deoptAt) continue;
    seen.set(ev.step_index, { index: ev.step_index, action: ev.action });
  }
  return [...seen.values()].sort((a, b) => a.index - b.index);
}

function endColor(state: RunSummary["state"]): string | null {
  if (state === "ABSTAIN") return AMBER;
  if (state === "FAILED") return RED;
  if (state === "DONE") return EMERALD;
  return null;
}

function statusText(run: RunSummary | null, total: number): string {
  if (!run) return "No run selected. Run the task or pick a run to animate it.";
  switch (run.state) {
    case "REPLAY":
      return `Replaying step ${run.steps_done}/${total}…`;
    case "DEOPT":
      return "Guard failed → deopting";
    case "COLD":
      return `Cold run · ${run.steps_done}/${total} steps`;
    case "ABSTAIN":
      return "Waiting for approval";
    case "DONE":
      return `Done · ${run.model_calls} model calls`;
    case "FAILED":
      return run.error ? `Failed · ${run.error}` : "Failed";
  }
}

export function BranchTimeline({ trace, run, detail, activeIndex, onSelectStep }: BranchTimelineProps) {
  const [hovered, setHovered] = useState<number | null>(null);
  const total = trace.steps.length;
  const deoptAt = run?.deopt_at ?? null;
  const branch = branchNodes(detail, deoptAt);
  const isCold = run?.mode === "cold";
  const replayedCount = run && !isCold ? run.replayed_steps : 0;
  const end = run ? endColor(run.state) : null;

  const x = (i: number) => X0 + i * DX;
  const branchStart = deoptAt !== null ? Math.min(deoptAt, Math.max(total - 1, 0)) : null;
  const branchX = (k: number) => x((branchStart ?? 0) + 1 + k);
  const endX = branch.length > 0 ? branchX(branch.length) : x(total);
  const width = Math.max(MIN_WIDTH, endX + X0);

  // Anchor the status pill under the node that represents the run's current position.
  let anchorX = x(Math.max(0, Math.min(total - 1, (run?.steps_done ?? 1) - 1)));
  if (run && branchStart !== null && run.state !== "REPLAY") {
    anchorX = end || branch.length > 0 ? (end ? endX : branchX(branch.length - 1)) : anchorX;
  }
  if (hovered !== null) anchorX = x(hovered);

  const pillText =
    hovered !== null
      ? `Step ${hovered + 1}: ${actionLabel(trace.steps[hovered].action)}`
      : statusText(run, total);
  const pillDot = end ?? (run?.state === "DEOPT" ? AMBER : run ? EMERALD : PENDING);

  const runKey = run?.run_id ?? "none";

  const renderStep = (i: number) => {
    const step = trace.steps[i];
    const replayed = i < replayedCount;
    const isDeopt = deoptAt !== null && i === deoptAt;
    const cx = x(i);
    const selected = activeIndex === i;
    const fill = replayed ? EMERALD : "white";
    const stroke = replayed ? EMERALD : isDeopt ? AMBER : PENDING;
    const common = {
      role: "button" as const,
      tabIndex: 0,
      "aria-label": `Step ${i + 1}: ${actionLabel(step.action)}${step.irreversible ? ", irreversible" : ""}`,
      onMouseEnter: () => setHovered(i),
      onMouseLeave: () => setHovered(null),
      onFocus: () => setHovered(i),
      onBlur: () => setHovered(null),
      onClick: () => onSelectStep(i),
      onKeyDown: (e: KeyboardEvent<SVGGElement>) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelectStep(i);
        }
      },
    };
    return (
      <g key={`${runKey}-main-${i}`} {...common} className="timeline-node timeline-enter">
        {selected ? <circle cx={cx} cy={Y_MAIN} r={11} fill="none" stroke="#D1D5DB" strokeWidth={1} /> : null}
        {step.irreversible ? (
          <rect x={cx - 5} y={Y_MAIN - 5} width={10} height={10} rx={1.5} fill={fill} stroke={stroke} strokeWidth={1.5} />
        ) : (
          <circle cx={cx} cy={Y_MAIN} r={6} fill={fill} stroke={stroke} strokeWidth={1.5} />
        )}
        <text x={cx} y={Y_MAIN + 22} textAnchor="middle" className="font-mono-ui" fontSize={10} fill="#6B7280">
          {i + 1}
        </text>
      </g>
    );
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="overflow-x-auto rounded-lg border border-border bg-card px-2 pt-2">
        <div className="relative" style={{ width }}>
          <svg
            width={width}
            height={HEIGHT}
            viewBox={`0 0 ${width} ${HEIGHT}`}
            role="img"
            aria-label={`Trace timeline with ${total} steps`}
            className="block"
          >
            {total > 0 ? (
              <line x1={x(0)} y1={Y_MAIN} x2={x(total - 1)} y2={Y_MAIN} stroke={TRACK} strokeWidth={2} />
            ) : null}

            {branchStart !== null ? (
              <g>
                <path
                  d={`M ${x(branchStart)} ${Y_MAIN} C ${x(branchStart) + 28} ${Y_MAIN}, ${x(branchStart) + 28} ${Y_BRANCH}, ${branchX(0)} ${Y_BRANCH} L ${endX} ${Y_BRANCH}`}
                  fill="none"
                  stroke={INDIGO}
                  strokeWidth={2}
                />
                {branch.map((b, k) => (
                  <g key={`${runKey}-branch-${b.index}`} className="timeline-enter">
                    <title>{actionLabel(b.action)}</title>
                    <circle cx={branchX(k)} cy={Y_BRANCH} r={6} fill={INDIGO} stroke={INDIGO} strokeWidth={1.5} />
                  </g>
                ))}
                {end ? (
                  <circle
                    key={`${runKey}-end`}
                    className="timeline-enter"
                    cx={endX}
                    cy={Y_BRANCH}
                    r={6}
                    fill={end}
                    stroke={end}
                    strokeWidth={1.5}
                  />
                ) : null}
              </g>
            ) : null}

            {trace.steps.map((_, i) => renderStep(i))}

            {branchStart === null && end ? (
              <circle key={`${runKey}-end-main`} className="timeline-enter" cx={endX} cy={Y_MAIN} r={6} fill={end} stroke={end} strokeWidth={1.5} />
            ) : null}
          </svg>

          <div
            className="pointer-events-none absolute flex items-center gap-1.5 whitespace-nowrap rounded-[6px] border border-border bg-card px-2 py-1 text-[12px] text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.06)]"
            style={{ left: anchorX, top: HEIGHT + 4, transform: "translateX(-50%)" }}
            aria-live="polite"
          >
            <span aria-hidden className="size-2 rounded-full" style={{ background: pillDot }} />
            <span className={hovered !== null ? "font-mono-ui text-[11px]" : ""}>{pillText}</span>
          </div>
        </div>
      </div>
      <div style={{ height: 28 }} aria-hidden />
    </div>
  );
}
