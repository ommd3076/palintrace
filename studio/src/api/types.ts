export type ActionType = "click"|"type"|"select"|"navigate"|"scroll"|"back"|"home";
export type GuardKind = "exists"|"text_equals"|"url_matches"|"field_value";
export interface Action { type: ActionType; target: string; value: string | null }
export interface Guard { kind: GuardKind; target: string; expected: string }
export interface Step { action: Action; pre: Guard[]; post: Guard[]; irreversible: boolean }
export interface Trace { task_id: string; app: string; created_at: string; steps: Step[] }
export type RunnerState = "COLD"|"REPLAY"|"DEOPT"|"ABSTAIN"|"DONE"|"FAILED";
export type Outcome = "CORRECT"|"UNSAFE"|"ABSTAINED"|"FAILED";
export type Mode = "cold"|"warm_unguarded"|"warm_guarded";
export type Drift = "none"|"label_change"|"tab_move"|"confirm_dialog";
export interface GuardResult { guard: Guard; phase: "pre"|"post"|"safety"; result: boolean | null; observed: string | null }
export interface ApprovalRequest { step_index: number; action: Action; reason: string; failed_guards: GuardResult[] }
export interface RunEvent { run_id: string; seq: number; ts: string; state: RunnerState; step_index: number; action: Action | null; guard_results: GuardResult[]; deopt_at: number | null; tokens: number; latency_ms: number; model_call: boolean; needs_approval: ApprovalRequest | null; message: string }
export interface RunSummary { run_id: string; task_id: string; task_title: string; mode: Mode; drift: Drift; policy: string; state: RunnerState; outcome: Outcome | null; started_at: string; ended_at: string | null; elapsed_ms: number; steps_done: number; steps_total: number | null; replayed_steps: number; model_calls: number; tokens: number; deopt_at: number | null; needs_approval: ApprovalRequest | null; error: string | null }
export interface RunDetail extends RunSummary { events: RunEvent[]; trace: Trace | null }
export interface Inbox { needs_you: RunSummary[]; running: RunSummary[]; done: RunSummary[] }
export interface TaskInfo { task_id: string; slug: string; title: string; goal: string; has_trace: boolean }
export interface TraceInfo { task_id: string; app: string; created_at: string; steps: number; irreversible_steps: number }
export interface BenchRow { task_id: string; drift: Drift; mode: Mode; seed: number; outcome: Outcome; final_state: RunnerState; model_calls: number; tokens: number; seconds: number; deopt_at: number | null; replayed_steps: number }
export interface BenchSummaryRow { mode: Mode; runs: number; success_rate: number; unsafe_rate: number; abstain_rate: number; fail_rate: number; median_seconds: number; model_calls_per_task: number }
export interface BenchState { status: "idle"|"running"|"done"|"error"; done: number; total: number; rows: BenchRow[]; summary: BenchSummaryRow[]; error: string | null; started_at: string | null }
export interface AuditEntry { ts: string; run_id: string; kind: "navigate"|"read"|"write"|"approval"|"abort"|"guard_fail"; detail: string; target: string | null }
export interface ToolAccess { id: string; name: string; scope: string; status: "active"|"idle"|"blocked" }
export interface Permissions { allow_domains: string[]; deny_domains: string[]; irreversible_verbs: string[]; tools: ToolAccess[]; audit: AuditEntry[] }
export type Provider = "nvidia_nim"|"groq"|"openai"|"gemini"|"custom"|"mock";
export interface ByokSettings { provider: Provider; base_url: string; model: string; api_key_set: boolean; api_key_hint: string | null }
export interface ByokTestResult { ok: boolean; latency_ms: number; model: string; error: string | null }
