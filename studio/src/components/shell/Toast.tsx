import { useEffect, useState } from "react";
import { onToast } from "@/lib/events-bus";

const VISIBLE_MS = 1800;

/** Single transient status line, bottom centre. Fed by emitToast(). */
export function ToastHost() {
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const off = onToast((next) => {
      setMessage(next);
      clearTimeout(timer);
      timer = setTimeout(() => setMessage(null), VISIBLE_MS);
    });
    return () => {
      off();
      clearTimeout(timer);
    };
  }, []);

  if (!message) return null;
  return (
    <div
      role="status"
      aria-live="polite"
      className="font-mono-ui fixed bottom-5 left-1/2 z-[60] -translate-x-1/2 rounded-[8px] border border-border bg-card px-3 py-2 text-[12px] text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.06)]"
    >
      {message}
    </div>
  );
}
