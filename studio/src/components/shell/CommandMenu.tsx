import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { listTasks } from "@/api/client";
import { startTask } from "@/api/actions";
import { useDrift, useUpsertRun } from "@/api/store";
import type { Drift, TaskInfo } from "@/api/types";
import {
  CommandMenu as CommandMenuRoot,
  CommandMenuDialog,
  CommandMenuEmpty,
  CommandMenuFooter,
  CommandMenuInput,
  CommandMenuList,
  type CommandMenuItemData,
} from "@/components/ui/command-menu";
import { emitToast } from "@/lib/events-bus";
import { DRIFT_ORDER } from "./useHotkeys";

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onOpenSettings: () => void;
  onOpenHud: () => void;
}

const NAV_ITEMS = [
  { value: "nav-inbox", label: "Inbox", to: "/" },
  { value: "nav-traces", label: "Traces", to: "/traces" },
  { value: "nav-bench", label: "Benchmark", to: "/bench" },
  { value: "nav-permissions", label: "Permissions", to: "/permissions" },
];

export function CommandPalette({ open, onOpenChange, onOpenSettings, onOpenHud }: CommandPaletteProps) {
  const navigate = useNavigate();
  const [drift, setDrift] = useDrift();
  const upsert = useUpsertRun();
  const [tasks, setTasks] = useState<TaskInfo[]>([]);

  useEffect(() => {
    if (!open) return;
    listTasks()
      .then(setTasks)
      .catch(() => setTasks([]));
  }, [open]);

  const items = useMemo<CommandMenuItemData[]>(() => {
    const close = () => onOpenChange(false);
    const navigateTo = (to: string) => () => {
      close();
      navigate(to);
    };
    const replay = (task: TaskInfo, mode: "cold" | "warm_guarded") => async () => {
      close();
      try {
        const run = await startTask(task.task_id, mode, drift);
        upsert(run);
        navigate(`/traces/${encodeURIComponent(task.task_id)}?run=${encodeURIComponent(run.run_id)}`);
        emitToast(`${mode === "cold" ? "Running" : "Replaying"} ${task.task_id}`);
      } catch (err) {
        emitToast(err instanceof Error ? err.message : "Could not start the run");
      }
    };
    const setDriftTo = (next: Drift) => async () => {
      close();
      try {
        await setDrift(next);
        emitToast(`Drift: ${next}`);
      } catch (err) {
        emitToast(err instanceof Error ? err.message : "Could not change drift");
      }
    };

    const list: CommandMenuItemData[] = [
      ...NAV_ITEMS.map((n) => ({ value: n.value, label: n.label, group: "Navigate", onSelect: navigateTo(n.to) })),
      ...tasks.flatMap((t) => [
        {
          value: `run-cold-${t.task_id}`,
          label: `Run ${t.title} cold`,
          description: t.task_id,
          group: "Run",
          keywords: [t.task_id, "cold"],
          onSelect: replay(t, "cold"),
        },
        {
          value: `replay-${t.task_id}`,
          label: `Replay ${t.title} guarded`,
          description: t.task_id,
          group: "Run",
          keywords: [t.task_id, "replay", "guarded"],
          onSelect: replay(t, "warm_guarded"),
        },
      ]),
      ...DRIFT_ORDER.map((d) => ({
        value: `drift-${d}`,
        label: d === "none" ? "Set drift: none" : `Set drift: ${d}`,
        description: d === drift ? "Current" : undefined,
        group: "Drift",
        onSelect: setDriftTo(d),
      })),
      {
        value: "settings-byok",
        label: "Open BYOK settings",
        group: "Settings",
        keywords: ["api key", "provider", "model"],
        onSelect: () => {
          close();
          onOpenSettings();
        },
      },
      {
        value: "help-shortcuts",
        label: "Keyboard shortcuts",
        group: "Help",
        shortcut: "?",
        onSelect: () => {
          close();
          onOpenHud();
        },
      },
    ];
    return list;
  }, [tasks, drift, setDrift, upsert, navigate, onOpenChange, onOpenSettings, onOpenHud]);

  return (
    <CommandMenuDialog
      open={open}
      onOpenChange={onOpenChange}
      shortcut={null}
      title="Command menu"
      description="Search for a command to run."
    >
      <CommandMenuRoot items={items} className="max-h-[420px]">
        <CommandMenuInput placeholder="Type a command or task name" />
        <CommandMenuList>
          <CommandMenuEmpty>No matching commands.</CommandMenuEmpty>
        </CommandMenuList>
        <CommandMenuFooter />
      </CommandMenuRoot>
    </CommandMenuDialog>
  );
}
