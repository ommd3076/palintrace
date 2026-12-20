import { getByok, startRun } from "./client";
import type { Drift, Mode, Provider, RunSummary } from "./types";

/** The backend only accepts "mock" or "byok" as a policy; any BYOK provider id maps to "byok". */
export function policyFor(provider: Provider): "mock" | "byok" {
  return provider === "mock" ? "mock" : "byok";
}

/** The policy the backend should use: the configured BYOK provider, or the offline mock. */
export async function currentPolicy(): Promise<string> {
  try {
    return policyFor((await getByok()).provider);
  } catch {
    return "mock";
  }
}

export async function startTask(taskId: string, mode: Mode, drift: Drift): Promise<RunSummary> {
  const policy = await currentPolicy();
  return startRun({ task_id: taskId, mode, drift, policy });
}
