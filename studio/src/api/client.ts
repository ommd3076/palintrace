import type {
  BenchState,
  ByokSettings,
  ByokTestResult,
  Drift,
  Inbox,
  Mode,
  Permissions,
  Provider,
  RunDetail,
  RunSummary,
  TaskInfo,
  TraceInfo,
  Trace,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly body: unknown;
  constructor(status: number, message: string, body: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (init?.body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(`${BASE}${path}`, { ...init, headers: { ...headers, ...(init?.headers as Record<string, string> | undefined) } });
  const text = await res.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  if (!res.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? String((body as { detail: unknown }).detail)
        : `HTTP ${res.status}`;
    throw new ApiError(res.status, detail, body);
  }
  return body as T;
}

const json = (value: unknown): string => JSON.stringify(value);

export interface StartRunInput {
  task_id: string;
  mode: Mode;
  drift: Drift;
  policy: string;
}

export interface StartBenchInput {
  tasks: string[];
  drifts: Drift[];
  seeds: number[];
  policy: string;
}

export interface PutByokInput {
  provider: Provider;
  base_url: string;
  model: string;
  api_key?: string;
}

export const getHealth = () => request<{ ok: boolean; version?: string }>("/health");

export const listRuns = () => request<RunSummary[]>("/runs");
export const getRun = (id: string) => request<RunDetail>(`/runs/${encodeURIComponent(id)}`);
export const startRun = (input: StartRunInput) =>
  request<RunSummary>("/runs", { method: "POST", body: json(input) });
export const approveRun = (id: string, decision: "approve" | "reject" | "takeover") =>
  request<RunSummary>(`/runs/${encodeURIComponent(id)}/approve`, {
    method: "POST",
    body: json({ decision }),
  });
export const abortRun = (id: string) =>
  request<RunSummary>(`/runs/${encodeURIComponent(id)}/abort`, { method: "POST" });

export const getInbox = () => request<Inbox>("/inbox");
export const listTasks = () => request<TaskInfo[]>("/tasks");
export const listTraces = () => request<TraceInfo[]>("/traces");
export const getTrace = (task_id: string) =>
  request<Trace>(`/traces/${encodeURIComponent(task_id)}`);

export const startBench = (input: StartBenchInput) =>
  request<BenchState>("/bench", { method: "POST", body: json(input) });
export const getBench = () => request<BenchState>("/bench");
export const benchCsvUrl = () => `${BASE}/bench/csv`;

export const getPermissions = () => request<Permissions>("/permissions");

export const getByok = () => request<ByokSettings>("/settings/byok");
export const putByok = (input: PutByokInput) =>
  request<ByokSettings>("/settings/byok", { method: "PUT", body: json(input) });
export const testByok = () =>
  request<ByokTestResult>("/settings/byok/test", { method: "POST" });

export const getDrift = () => request<{ drift: Drift }>("/drift");
export const setDrift = (drift: Drift) =>
  request<{ drift: Drift }>("/drift", { method: "PUT", body: json({ drift }) });

