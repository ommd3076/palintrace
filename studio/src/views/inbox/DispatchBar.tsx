import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { consumePromptFocus, onPromptFocus } from "@/lib/events-bus";
import { PromptBar } from "@/components/ui/prompt-bar";
import { Select, SelectContent, SelectItem, SelectTrigger } from "@/components/ui/select";
import { getByok, type StartRunInput } from "@/api/client";
import { policyFor } from "@/api/actions";
import type { Drift, Mode, TaskInfo } from "@/api/types";

const MODES: { value: Mode; label: string }[] = [
  { value: "cold", label: "cold" },
  { value: "warm_unguarded", label: "warm_unguarded" },
  { value: "warm_guarded", label: "warm_guarded" },
];

const DRIFTS: { value: Drift; label: string }[] = [
  { value: "none", label: "none" },
  { value: "label_change", label: "label_change" },
  { value: "tab_move", label: "tab_move" },
  { value: "confirm_dialog", label: "confirm_dialog" },
];

/** Picks the task whose title best matches free text. Exact, then substring, then any word match. */
export function matchTask(text: string, tasks: TaskInfo[]): TaskInfo | null {
  const q = text.trim().toLowerCase();
  if (!q) return null;
  const titleOf = (t: TaskInfo) => t.title.toLowerCase();
  const exact = tasks.find((t) => titleOf(t) === q);
  if (exact) return exact;
  const contains = tasks.find((t) => titleOf(t).includes(q) || q.includes(titleOf(t)));
  if (contains) return contains;
  const words = q.split(/\s+/).filter((w) => w.length > 2);
  const haystack = (t: TaskInfo) => `${titleOf(t)} ${t.slug.replace(/_/g, " ")}`;
  return tasks.find((t) => words.some((w) => haystack(t).includes(w))) ?? null;
}

interface DispatchBarProps {
  tasks: TaskInfo[];
  defaultDrift: Drift;
  onDispatch: (input: StartRunInput) => void;
}

export function DispatchBar({ tasks, defaultDrift, onDispatch }: DispatchBarProps) {
  const [taskId, setTaskId] = useState<string>("");
  const [mode, setMode] = useState<Mode>("cold");
  const [drift, setDrift] = useState<Drift>(defaultDrift);
  const [policy, setPolicy] = useState<"mock" | "byok">("mock");
  const [hint, setHint] = useState<string | null>(null);
  const sectionRef = useRef<HTMLElement>(null);

  const focusPrompt = useCallback(() => {
    sectionRef.current?.querySelector<HTMLElement>("textarea, input")?.focus();
  }, []);

  // N (global hotkey) asks for the prompt: claim a request made before mount, and any made while mounted.
  useEffect(() => {
    if (consumePromptFocus()) focusPrompt();
    return onPromptFocus(() => {
      if (consumePromptFocus()) focusPrompt();
    });
  }, [focusPrompt]);

  useEffect(() => {
    getByok()
      .then((s) => setPolicy(policyFor(s.provider)))
      .catch(() => setPolicy("mock"));
  }, []);

  useEffect(() => {
    if (!taskId && tasks.length > 0) setTaskId(tasks[0].task_id);
  }, [tasks, taskId]);

  const selectedTitle = useMemo(
    () => tasks.find((t) => t.task_id === taskId)?.title ?? "",
    [tasks, taskId],
  );

  const dispatch = (chosenId: string) => {
    if (!chosenId) return;
    onDispatch({ task_id: chosenId, mode, drift, policy });
  };

  const onSend = (text: string) => {
    const matched = matchTask(text, tasks);
    if (matched) {
      setTaskId(matched.task_id);
      setHint(`Matched "${matched.title}"`);
      dispatch(matched.task_id);
    } else {
      setHint(`No task title matched. Using ${selectedTitle || "the selected task"}.`);
      dispatch(taskId);
    }
  };

  return (
    <section ref={sectionRef} className="flex flex-col gap-3 rounded-lg border border-border bg-card p-3 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
      <PromptBar
        placeholder="Describe a task to dispatch, e.g. update a patient record"
        onSend={onSend}
        showAttach={false}
        showModelPicker={false}
        showDictation={false}
      />
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-[12px] text-muted-foreground">
          Task
          <Select value={taskId} onValueChange={setTaskId} disabled={tasks.length === 0}>
            <SelectTrigger />
            <SelectContent>
              {tasks.map((t, index) => (
                <SelectItem key={t.task_id} index={index} value={t.task_id}>
                  {t.title}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <label className="flex w-[170px] flex-col gap-1 text-[12px] text-muted-foreground">
          Mode
          <Select value={mode} onValueChange={(v) => setMode(v as Mode)}>
            <SelectTrigger />
            <SelectContent>
              {MODES.map((m, index) => (
                <SelectItem key={m.value} index={index} value={m.value}>
                  {m.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <label className="flex w-[170px] flex-col gap-1 text-[12px] text-muted-foreground">
          Drift
          <Select value={drift} onValueChange={(v) => setDrift(v as Drift)}>
            <SelectTrigger />
            <SelectContent>
              {DRIFTS.map((d, index) => (
                <SelectItem key={d.value} index={index} value={d.value}>
                  {d.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <button
          type="button"
          disabled={!taskId}
          onClick={() => dispatch(taskId)}
          className="h-8 rounded-[6px] bg-foreground px-3 text-[13px] font-medium text-background disabled:opacity-50"
        >
          Dispatch
        </button>
      </div>
      {hint ? <p className="font-mono-ui text-[11px] text-muted-foreground">{hint}</p> : null}
    </section>
  );
}
