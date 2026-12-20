import { useEffect, useRef } from "react";

const SHORTCUTS: { keys: string[]; label: string }[] = [
  { keys: ["Ctrl/⌘", "K"], label: "Open the command menu" },
  { keys: ["1"], label: "Inbox" },
  { keys: ["2"], label: "Traces" },
  { keys: ["3"], label: "Benchmark" },
  { keys: ["4"], label: "Permissions" },
  { keys: ["N"], label: "Focus the dispatch prompt" },
  { keys: ["R"], label: "Replay the selected trace guarded" },
  { keys: ["Shift", "D"], label: "Cycle drift" },
  { keys: ["Esc"], label: "Stop all running runs" },
  { keys: ["Ctrl/⌘", "."], label: "Stop all running runs" },
  { keys: ["?"], label: "Show or hide this panel" },
];

interface ShortcutsHudProps {
  open: boolean;
  onClose: () => void;
}

export function ShortcutsHud({ open, onClose }: ShortcutsHudProps) {
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) closeRef.current?.focus();
  }, [open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button type="button" aria-label="Close keyboard shortcuts" className="absolute inset-0 bg-black/10" onClick={onClose} />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="shortcuts-title"
        className="relative w-full max-w-[560px] rounded-lg border border-border bg-card p-5 shadow-[0_1px_2px_rgba(0,0,0,0.06)]"
      >
        <header className="mb-4 flex items-center justify-between">
          <h2 id="shortcuts-title" className="text-[15px] font-medium text-foreground">
            Keyboard shortcuts
          </h2>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            className="rounded-[6px] px-2 py-1 text-[12px] text-muted-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40"
          >
            Close
          </button>
        </header>
        <ul className="grid grid-cols-1 gap-x-8 gap-y-2.5 sm:grid-cols-2">
          {SHORTCUTS.map((s) => (
            <li key={s.label + s.keys.join()} className="flex items-center justify-between gap-3 text-[13px] text-foreground">
              <span className="text-muted-foreground">{s.label}</span>
              <span className="flex shrink-0 items-center gap-1">
                {s.keys.map((k) => (
                  <kbd
                    key={k}
                    className="font-mono-ui rounded-[4px] border border-border bg-background px-1.5 py-px text-[11px] leading-4 text-foreground"
                  >
                    {k}
                  </kbd>
                ))}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
