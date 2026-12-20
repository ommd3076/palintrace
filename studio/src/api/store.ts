import {
  createContext,
  createElement,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import * as client from "./client";
import { useEventStream, type ConnectionStatus } from "./events";
import type {
  AuditEntry,
  BenchState,
  Drift,
  RunEvent,
  RunSummary,
  RunnerState,
} from "./types";

export interface Inbox {
  needsYou: RunSummary[];
  running: RunSummary[];
  done: RunSummary[];
}

export interface StudioState {
  runs: Record<string, RunSummary>;
  selectedRunId: string | null;
  bench: BenchState | null;
  drift: Drift;
  audit: AuditEntry[];
  connection: ConnectionStatus;
  hydrated: boolean;
  hydrateError: string | null;
}

const AUDIT_LIMIT = 200;

const initialState: StudioState = {
  runs: {},
  selectedRunId: null,
  bench: null,
  drift: "none",
  audit: [],
  connection: "connecting",
  hydrated: false,
  hydrateError: null,
};

/** Minimal external store: no extra libraries, read via useSyncExternalStore. */
class Store {
  private state: StudioState = initialState;
  private listeners = new Set<() => void>();

  getState = (): StudioState => this.state;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  setState(patch: Partial<StudioState> | ((s: StudioState) => Partial<StudioState>)) {
    const next = typeof patch === "function" ? patch(this.state) : patch;
    this.state = { ...this.state, ...next };
    this.listeners.forEach((l) => l());
  }

  upsertRun(run: RunSummary) {
    this.setState((s) => ({ runs: { ...s.runs, [run.run_id]: run } }));
  }

  applyStep(event: RunEvent) {
    this.setState((s) => {
      const existing = s.runs[event.run_id];
      if (!existing) return {};
      const merged: RunSummary = {
        ...existing,
        state: event.state as RunnerState,
        // Mirrors the backend: every performed action counts as one step, DEOPT actions included.
        steps_done: existing.steps_done + (event.action !== null && !event.model_call ? 1 : 0),
        tokens: existing.tokens + (event.model_call ? event.tokens : 0),
        needs_approval: event.needs_approval,
        deopt_at: event.deopt_at ?? existing.deopt_at,
      };
      return { runs: { ...s.runs, [event.run_id]: merged } };
    });
  }

  applyAudit(entry: AuditEntry) {
    this.setState((s) => ({ audit: [entry, ...s.audit].slice(0, AUDIT_LIMIT) }));
  }
}

const StoreContext = createContext<Store | null>(null);

export function StudioStoreProvider({ children }: { children: ReactNode }) {
  const storeRef = useRef<Store | null>(null);
  if (storeRef.current === null) storeRef.current = new Store();
  const store = storeRef.current;

  const connection = useEventStream({
    onRun: (run) => store.upsertRun(run),
    onStep: (event) => store.applyStep(event),
    onBench: (bench) => store.setState({ bench }),
    onAudit: (entry) => store.applyAudit(entry),
  });

  useEffect(() => {
    store.setState({ connection });
  }, [connection, store]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [runs, bench, drift, permissions] = await Promise.all([
          client.listRuns(),
          client.getBench(),
          client.getDrift(),
          client.getPermissions(),
        ]);
        if (cancelled) return;
        const byId: Record<string, RunSummary> = {};
        for (const r of runs) byId[r.run_id] = r;
        store.setState((s) => ({
          runs: { ...byId, ...s.runs },
          bench,
          drift: drift.drift,
          audit: s.audit.length ? s.audit : permissions.audit.slice(0, AUDIT_LIMIT),
          hydrated: true,
          hydrateError: null,
        }));
      } catch (err) {
        if (cancelled) return;
        store.setState({
          hydrated: true,
          hydrateError: err instanceof Error ? err.message : "Hydration failed",
        });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [store]);

  return createElement(StoreContext.Provider, { value: store }, children);
}

function useStoreInstance(): Store {
  const store = useContext(StoreContext);
  if (!store) throw new Error("useStudioStore must be used inside StudioStoreProvider");
  return store;
}

export function useStudioStore<T>(selector: (s: StudioState) => T): T {
  const store = useStoreInstance();
  return useSyncExternalStore(
    store.subscribe,
    () => selector(store.getState()),
    () => selector(store.getState()),
  );
}

export function useRuns(): Record<string, RunSummary> {
  return useStudioStore((s) => s.runs);
}

export function useRun(runId: string | null | undefined): RunSummary | undefined {
  return useStudioStore((s) => (runId ? s.runs[runId] : undefined));
}

export function useInbox(): Inbox {
  const runs = useRuns();
  return useMemo(() => {
    const all = Object.values(runs).sort((a, b) => b.started_at.localeCompare(a.started_at));
    const inbox: Inbox = { needsYou: [], running: [], done: [] };
    for (const r of all) {
      if (r.state === "ABSTAIN") inbox.needsYou.push(r);
      else if (r.state === "COLD" || r.state === "REPLAY" || r.state === "DEOPT") inbox.running.push(r);
      else if (r.state === "DONE" || r.state === "FAILED") inbox.done.push(r);
    }
    return inbox;
  }, [runs]);
}

export function useSelectedRunId(): [string | null, (id: string | null) => void] {
  const selected = useStudioStore((s) => s.selectedRunId);
  const store = useStoreInstance();
  const select = useCallback(
    (id: string | null) => store.setState({ selectedRunId: id }),
    [store],
  );
  return [selected, select];
}

export function useDrift(): [Drift, (drift: Drift) => Promise<void>] {
  const drift = useStudioStore((s) => s.drift);
  const store = useStoreInstance();
  const update = useCallback(
    async (next: Drift) => {
      const res = await client.setDrift(next);
      store.setState({ drift: res.drift });
    },
    [store],
  );
  return [drift, update];
}

export function useConnection(): ConnectionStatus {
  return useStudioStore((s) => s.connection);
}

export function useBench(): BenchState | null {
  return useStudioStore((s) => s.bench);
}

export function useAudit(): AuditEntry[] {
  return useStudioStore((s) => s.audit);
}

export function useUpsertRun(): (run: RunSummary) => void {
  const store = useStoreInstance();
  return useCallback((run: RunSummary) => store.upsertRun(run), [store]);
}
