import { useEffect, useRef } from "react";
import type { RunSummary } from "@/api/types";
import { NeedsYouPanel } from "./NeedsYouPanel";

interface ApprovalSheetProps {
  run: RunSummary;
  busy: boolean;
  onClose: () => void;
  onDecide: (decision: "approve" | "reject" | "takeover") => void;
  onOpenTrace: () => void;
}

/**
 * Right-side panel over the board with the full approval details. Esc closes it. The Esc
 * listener runs in the capture phase and stops propagation, so the global run-stop hotkey
 * does not also fire.
 */
export function ApprovalSheet({ run, busy, onClose, onDecide, onOpenTrace }: ApprovalSheetProps) {
  const panelRef = useRef<HTMLElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    panelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopImmediatePropagation();
      closeRef.current();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, []);

  return (
    <aside
      ref={panelRef}
      tabIndex={-1}
      role="dialog"
      aria-modal="false"
      aria-labelledby="approval-sheet-title"
      data-sheet-open
      className="fixed inset-y-0 right-0 z-30 flex w-[480px] max-w-full min-w-[440px] flex-col border-l border-border bg-card outline-none"
    >
      <header className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 id="approval-sheet-title" className="truncate text-[14px] font-medium text-foreground">
            {run.task_title}
          </h2>
          <span className="font-mono-ui truncate text-[11px] text-muted-foreground">
            Needs you · {run.mode} · drift {run.drift} · {run.policy} · Esc closes
          </span>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close approval panel"
          className="shrink-0 rounded-[6px] px-2 py-1 text-[12px] text-muted-foreground hover:bg-muted hover:text-foreground"
        >
          Close
        </button>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
        {run.needs_approval ? (
          <NeedsYouPanel request={run.needs_approval} busy={busy} onDecide={onDecide} />
        ) : (
          <p className="text-[13px] text-muted-foreground">No decision is pending for this run.</p>
        )}
      </div>
      <footer className="border-t border-border px-5 py-3">
        <button
          type="button"
          onClick={onOpenTrace}
          className="rounded-[6px] px-2 py-1 text-[12px] text-[#4F46E5] hover:underline"
        >
          Open trace
        </button>
      </footer>
    </aside>
  );
}
