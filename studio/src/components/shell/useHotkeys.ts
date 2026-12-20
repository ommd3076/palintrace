import { useEffect, useRef } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { abortRun } from "@/api/client";
import { startTask } from "@/api/actions";
import { useDrift, useRuns, useSelectedRunId, useUpsertRun } from "@/api/store";
import type { Drift } from "@/api/types";
import { emitToast, requestPromptFocus } from "@/lib/events-bus";
import { isActiveRun } from "@/lib/trace-view";

export const DRIFT_ORDER: Drift[] = ["none", "label_change", "tab_move", "confirm_dialog"];

interface HotkeyOptions {
  overlayOpen: boolean;
  onToggleMenu: () => void;
  onToggleHud: () => void;
  onCloseOverlays: () => void;
}

function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

/**
 * Global keyboard shortcuts. Ignored while typing, except Esc, Cmd/Ctrl+K and Cmd/Ctrl+. which
 * always apply. Handlers read the latest state through a ref so the listener is attached once.
 */
export function useHotkeys(options: HotkeyOptions): void {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const runs = useRuns();
  const [selectedRunId] = useSelectedRunId();
  const [drift, setDrift] = useDrift();
  const upsert = useUpsertRun();

  const latest = useRef({ options, pathname, runs, selectedRunId, drift, navigate, setDrift, upsert });
  latest.current = { options, pathname, runs, selectedRunId, drift, navigate, setDrift, upsert };

  useEffect(() => {
    const stopRunning = async () => {
      const { runs: all, upsert: put } = latest.current;
      const active = Object.values(all).filter(isActiveRun);
      if (active.length === 0) {
        emitToast("No running runs to stop");
        return;
      }
      const results = await Promise.allSettled(active.map((r) => abortRun(r.run_id)));
      let stopped = 0;
      for (const res of results) {
        if (res.status === "fulfilled") {
          put(res.value);
          stopped += 1;
        }
      }
      emitToast(`Stopped ${stopped} of ${active.length} run(s)`);
    };

    const replayGuarded = async () => {
      const { pathname: path, runs: all, selectedRunId: selected, drift: currentDrift, navigate: go, upsert: put } = latest.current;
      const match = path.match(/^\/traces\/([^/]+)/);
      let taskId: string | null = match ? decodeURIComponent(match[1]) : null;
      if (!taskId && selected && all[selected]) taskId = all[selected].task_id;
      if (!taskId) {
        emitToast("Open a trace or select a run first");
        return;
      }
      try {
        const run = await startTask(taskId, "warm_guarded", currentDrift);
        put(run);
        go(`/traces/${encodeURIComponent(taskId)}?run=${encodeURIComponent(run.run_id)}`);
        emitToast(`Replaying ${taskId} guarded`);
      } catch (err) {
        emitToast(err instanceof Error ? err.message : "Replay failed");
      }
    };

    const cycleDrift = async () => {
      const { drift: current, setDrift: update } = latest.current;
      const next = DRIFT_ORDER[(DRIFT_ORDER.indexOf(current) + 1) % DRIFT_ORDER.length];
      try {
        await update(next);
        emitToast(`Drift: ${next}`);
      } catch (err) {
        emitToast(err instanceof Error ? err.message : "Could not change drift");
      }
    };

    const onKey = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      const { options: opts, navigate: go } = latest.current;

      if (mod && (e.key === "k" || e.key === "K")) {
        e.preventDefault();
        opts.onToggleMenu();
        return;
      }
      if (mod && e.key === ".") {
        e.preventDefault();
        void stopRunning();
        return;
      }
      if (e.key === "Escape") {
        if (opts.overlayOpen) {
          opts.onCloseOverlays();
          return;
        }
        // An open side sheet (the approval panel) owns Escape and closes itself.
        if (document.querySelector("[data-sheet-open]")) return;
        void stopRunning();
        return;
      }
      if (mod || e.altKey || isEditable(e.target)) return;

      if (e.shiftKey && e.key === "D") {
        e.preventDefault();
        void cycleDrift();
        return;
      }
      // "?" is produced with Shift on most layouts, so it is handled before the Shift guard.
      if (e.key === "?") {
        e.preventDefault();
        opts.onToggleHud();
        return;
      }
      if (e.shiftKey) return;
      switch (e.key) {
        case "n":
        case "N":
          go("/");
          requestPromptFocus();
          break;
        case "r":
        case "R":
          void replayGuarded();
          break;
        default:
          break;
      }
    };

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}
