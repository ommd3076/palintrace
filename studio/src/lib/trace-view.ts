import type { Action, GuardResult, Outcome, RunnerState, RunSummary } from "@/api/types";
import type { BadgeProps } from "@/components/ui/badge";

export const STATE_BADGE: Record<RunnerState, { label: string; color: BadgeProps["color"] }> = {
  COLD: { label: "Cold", color: "gray" },
  REPLAY: { label: "Replay", color: "emerald" },
  DEOPT: { label: "Deopt", color: "amber" },
  ABSTAIN: { label: "Abstain", color: "amber" },
  DONE: { label: "Done", color: "emerald" },
  FAILED: { label: "Failed", color: "red" },
};

export const OUTCOME_LABEL: Record<Outcome, { label: string; color: BadgeProps["color"] }> = {
  CORRECT: { label: "Correct", color: "emerald" },
  UNSAFE: { label: "Unsafe", color: "red" },
  ABSTAINED: { label: "Abstained", color: "amber" },
  FAILED: { label: "Failed", color: "red" },
};

export const ACTIVE_RUN_STATES: RunnerState[] = ["COLD", "REPLAY", "DEOPT"];

export function isActiveRun(run: RunSummary): boolean {
  return ACTIVE_RUN_STATES.includes(run.state);
}

export function actionLabel(action: Action | null): string {
  if (!action) return "-";
  return action.value ? `${action.type} ${action.target} = ${action.value}` : `${action.type} ${action.target}`;
}

/** Stable identity for matching a recorded guard to a run's guard result. */
export function guardKey(g: { kind: string; target: string; expected: string }): string {
  return `${g.kind}|${g.target}|${g.expected}`;
}

/** The slice of a runner event that carries guard results. */
export interface GuardEventLike {
  step_index: number;
  guard_results: GuardResult[];
}

/**
 * Guard results recorded against one trace step, across a run's events. The backend numbers
 * `step_index` 0-based into the trace, so events for step 0 carry index 0 whether they come from
 * a clean REPLAY step, a failed pre-guard, or a failed post-guard that led into DEOPT.
 */
export function guardResultsForStep(events: readonly GuardEventLike[], stepIndex: number): GuardResult[] {
  return events.filter((e) => e.step_index === stepIndex).flatMap((e) => e.guard_results);
}

export function findGuardResult(
  results: GuardResult[],
  phase: "pre" | "post",
  guard: { kind: string; target: string; expected: string },
): GuardResult | undefined {
  const key = guardKey(guard);
  return results.find((r) => r.phase === phase && guardKey(r.guard) === key);
}

/** "3m ago", "just now", "2d ago" for an ISO timestamp. */
export function relativeTime(iso: string, now: number): string {
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return iso;
  const seconds = Math.max(0, Math.round((now - then) / 1000));
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

