import { useEffect, useState } from "react";
import { Outlet, useNavigate } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { SettingsDrawer } from "./SettingsDrawer";
import { CommandPalette } from "./CommandMenu";
import { ShortcutsHud } from "./ShortcutsHud";
import { ToastHost } from "./Toast";
import { useHotkeys } from "./useHotkeys";

const SHORTCUTS: Record<string, string> = {
  "1": "/",
  "2": "/traces",
  "3": "/bench",
  "4": "/permissions",
};

function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

export function AppShell() {
  const navigate = useNavigate();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [hudOpen, setHudOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || isEditable(e.target)) return;
      const to = SHORTCUTS[e.key];
      if (to) navigate(to);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate]);

  useHotkeys({
    overlayOpen: settingsOpen || menuOpen || hudOpen,
    onToggleMenu: () => setMenuOpen((open) => !open),
    onToggleHud: () => setHudOpen((open) => !open),
    onCloseOverlays: () => {
      setMenuOpen(false);
      setHudOpen(false);
      setSettingsOpen(false);
    },
  });

  return (
    <div className="flex h-dvh w-dvw overflow-hidden bg-background text-foreground">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onOpenSettings={() => setSettingsOpen(true)} />
        <main className="min-h-0 flex-1 overflow-y-auto px-8 py-6">
          <div className="mx-auto max-w-[1120px]">
            <Outlet />
          </div>
        </main>
      </div>
      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <CommandPalette
        open={menuOpen}
        onOpenChange={setMenuOpen}
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenHud={() => setHudOpen(true)}
      />
      <ShortcutsHud open={hudOpen} onClose={() => setHudOpen(false)} />
      <ToastHost />
    </div>
  );
}
