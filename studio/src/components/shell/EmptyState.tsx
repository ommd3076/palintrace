interface EmptyStateProps {
  title: string;
  description: string;
}

export function EmptyState({ title, description }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-start gap-1 rounded-lg border border-border bg-card px-5 py-6 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
      <p className="text-[13px] font-medium text-foreground">{title}</p>
      <p className="text-[13px] text-muted-foreground">{description}</p>
    </div>
  );
}
