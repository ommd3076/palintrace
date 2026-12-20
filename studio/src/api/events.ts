import { useEffect, useRef, useState } from "react";
import type { AuditEntry, BenchState, RunEvent, RunSummary } from "./types";

export type ConnectionStatus = "connecting" | "live" | "offline";

export interface StreamHandlers {
  onRun?: (run: RunSummary) => void;
  onStep?: (event: RunEvent) => void;
  onBench?: (bench: BenchState) => void;
  onAudit?: (entry: AuditEntry) => void;
}

const MIN_BACKOFF_MS = 500;
const MAX_BACKOFF_MS = 15_000;

/**
 * Subscribes to GET /api/events (SSE). Named events: run, step, bench, audit.
 * Reconnects with exponential backoff. Handlers are read through a ref so
 * the EventSource is not torn down when callers pass fresh closures.
 */
export function useEventStream(handlers: StreamHandlers): ConnectionStatus {
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;
  const [status, setStatus] = useState<ConnectionStatus>("connecting");

  useEffect(() => {
    let source: EventSource | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let backoff = MIN_BACKOFF_MS;
    let disposed = false;

    const parse = <T,>(raw: MessageEvent<string>): T | null => {
      try {
        return JSON.parse(raw.data) as T;
      } catch {
        return null;
      }
    };

    const connect = () => {
      if (disposed) return;
      setStatus("connecting");
      source = new EventSource("/api/events");

      source.onopen = () => {
        backoff = MIN_BACKOFF_MS;
        setStatus("live");
      };

      source.addEventListener("run", (e) => {
        const data = parse<RunSummary>(e as MessageEvent<string>);
        if (data) handlersRef.current.onRun?.(data);
      });
      source.addEventListener("step", (e) => {
        const data = parse<RunEvent>(e as MessageEvent<string>);
        if (data) handlersRef.current.onStep?.(data);
      });
      source.addEventListener("bench", (e) => {
        const data = parse<BenchState>(e as MessageEvent<string>);
        if (data) handlersRef.current.onBench?.(data);
      });
      source.addEventListener("audit", (e) => {
        const data = parse<AuditEntry>(e as MessageEvent<string>);
        if (data) handlersRef.current.onAudit?.(data);
      });

      source.onerror = () => {
        source?.close();
        source = null;
        if (disposed) return;
        setStatus("offline");
        retryTimer = setTimeout(connect, backoff);
        backoff = Math.min(backoff * 2, MAX_BACKOFF_MS);
      };
    };

    connect();

    return () => {
      disposed = true;
      if (retryTimer) clearTimeout(retryTimer);
      source?.close();
    };
  }, []);

  return status;
}
