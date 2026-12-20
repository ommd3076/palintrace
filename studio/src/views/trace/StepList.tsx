import type { Step } from "@/api/types";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

interface StepListProps {
  steps: Step[];
  activeIndex: number | null;
  replayedCount: number;
  onSelect: (index: number) => void;
}

export function StepList({ steps, activeIndex, replayedCount, onSelect }: StepListProps) {
  return (
    <ol className="flex flex-col gap-px overflow-hidden rounded-lg border border-border bg-card" aria-label="Trace steps">
      {steps.map((step, i) => {
        const active = activeIndex === i;
        const replayed = i < replayedCount;
        return (
          <li key={i}>
            <button
              type="button"
              onClick={() => onSelect(i)}
              aria-pressed={active}
              className={cn(
                "flex w-full items-center gap-2.5 px-3 py-2 text-left text-[12px] transition-colors outline-none",
                "focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40 focus-visible:ring-inset",
                active ? "bg-[#EEF2FF]" : "hover:bg-accent",
              )}
            >
              <span className="font-mono-ui w-5 shrink-0 text-muted-foreground">{i + 1}</span>
              <span
                aria-hidden
                className={cn("size-2 shrink-0 rounded-full border", replayed ? "border-[#059669] bg-[#059669]" : "border-[#9CA3AF]")}
              />
              <Badge variant="ghost" size="sm" color="gray">
                {step.action.type}
              </Badge>
              <span className="font-mono-ui min-w-0 flex-1 truncate text-foreground">{step.action.target}</span>
              {step.action.value ? (
                <span className="font-mono-ui max-w-[80px] truncate text-muted-foreground">{step.action.value}</span>
              ) : null}
              {step.irreversible ? (
                <Badge variant="dot" size="sm" color="amber">
                  Irreversible
                </Badge>
              ) : null}
            </button>
          </li>
        );
      })}
    </ol>
  );
}
