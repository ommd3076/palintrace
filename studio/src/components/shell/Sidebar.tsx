import { NavLink } from "react-router-dom";
import { useConnection, useDrift } from "@/api/store";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/", label: "Inbox", key: "1", end: true },
  { to: "/traces", label: "Traces", key: "2", end: false },
  { to: "/bench", label: "Benchmark", key: "3", end: false },
  { to: "/permissions", label: "Permissions", key: "4", end: false },
];

export function Sidebar() {
  const connection = useConnection();
  const [drift] = useDrift();
  const live = connection === "live";

  return (
    <aside className="flex h-full w-[220px] shrink-0 flex-col border-r border-border bg-card">
      <div className="px-4 pt-4 pb-5">
        <div className="flex items-baseline gap-1.5">
          <span className="text-[15px] font-medium text-foreground">Deopt</span>
          <span className="text-[13px] text-muted-foreground">Studio</span>
        </div>
      </div>

      <nav className="flex flex-col gap-0.5 px-2" aria-label="Primary">
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                "flex h-8 items-center justify-between rounded-[6px] px-2.5 text-[13px] transition-colors",
                isActive
                  ? "bg-[#EEF2FF] font-medium text-[#4F46E5]"
                  : "text-foreground hover:bg-accent",
              )
            }
          >
            <span>{item.label}</span>
            <kbd className="font-mono-ui rounded border border-border px-1 text-[11px] leading-4 text-muted-foreground">
              {item.key}
            </kbd>
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto flex flex-col gap-2 border-t border-border px-4 py-3">
        <div className="flex items-center gap-2 text-[12px] text-muted-foreground">
          <span
            aria-hidden
            className={cn("size-2 rounded-full", live ? "bg-[#059669]" : "bg-muted-foreground/40")}
          />
          <span>{live ? "Live" : connection === "connecting" ? "Connecting" : "Offline"}</span>
        </div>
        <div className="flex items-center justify-between text-[12px] text-muted-foreground">
          <span>Drift</span>
          <span className="font-mono-ui rounded border border-border px-1.5 py-px text-[11px] text-foreground">
            {drift}
          </span>
        </div>
      </div>
    </aside>
  );
}
