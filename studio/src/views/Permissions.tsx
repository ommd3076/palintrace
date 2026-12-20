import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getPermissions } from "@/api/client";
import { useAudit, useRuns } from "@/api/store";
import type { AuditEntry, Permissions as PermissionsData, ToolAccess } from "@/api/types";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Banner, BannerDescription, BannerTitle } from "@/components/ui/banner";
import { TabsSubtle, TabsSubtleItem } from "@/components/ui/tabs-subtle";
import { Table, TableBody, TableCell, TableEmpty, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState } from "@/components/shell/EmptyState";
import { PageHeader } from "@/components/shell/PageHeader";
import { formatTime } from "@/lib/format";

const KINDS: AuditEntry["kind"][] = ["navigate", "read", "write", "approval", "abort", "guard_fail"];

const KIND_BADGE: Record<AuditEntry["kind"], BadgeProps["color"]> = {
  navigate: "gray",
  read: "blue",
  write: "amber",
  approval: "emerald",
  abort: "red",
  guard_fail: "red",
};

const TOOL_BADGE: Record<ToolAccess["status"], { label: string; color: BadgeProps["color"] }> = {
  active: { label: "Active", color: "emerald" },
  idle: { label: "Idle", color: "gray" },
  blocked: { label: "Blocked", color: "red" },
};

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2 rounded-lg border border-border bg-card p-4">
      <h2 className="text-[13px] font-medium text-foreground">{title}</h2>
      {children}
    </section>
  );
}

function DomainList({ domains, dot, empty }: { domains: string[]; dot: string; empty: string }) {
  if (domains.length === 0) return <p className="text-[12px] text-muted-foreground">{empty}</p>;
  return (
    <ul className="flex flex-col gap-1">
      {domains.map((d) =>
        d === "*" ? (
          <li key={d} className="flex items-center gap-2 text-[12px] text-foreground">
            <span aria-hidden className="size-1.5 rounded-full" style={{ background: dot }} />
            Everything not on the allowlist
          </li>
        ) : (
          <li key={d} className="font-mono-ui flex items-center gap-2 text-[12px] text-foreground">
            <span aria-hidden className="size-1.5 rounded-full" style={{ background: dot }} />
            {d}
          </li>
        ),
      )}
    </ul>
  );
}

export function Permissions() {
  const [data, setData] = useState<PermissionsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [kindIndex, setKindIndex] = useState(0);
  const audit = useAudit();
  const runs = useRuns();

  useEffect(() => {
    getPermissions()
      .then(setData)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Could not load permissions"));
  }, []);

  const kind = kindIndex === 0 ? null : KINDS[kindIndex - 1];
  const entries = kind ? audit.filter((e) => e.kind === kind) : audit;

  return (
    <>
      <PageHeader title="Permissions" description="What can Deopt access, and what has it touched?" />

      {error ? (
        <Banner status="error" className="mb-5">
          <BannerTitle>Permissions unavailable</BannerTitle>
          <BannerDescription>{error}</BannerDescription>
        </Banner>
      ) : null}

      {!data && !error ? <p className="text-[13px] text-muted-foreground">Loading access manifest</p> : null}

      {data ? (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
          <div className="flex flex-col gap-5">
            <h2 className="sr-only">What can Deopt access?</h2>
            <Section title="Domain allowlist">
              <DomainList domains={data.allow_domains} dot="#059669" empty="No domains allowed. Add one in the backend config." />
            </Section>
            <Section title="Domain denylist">
              <DomainList domains={data.deny_domains} dot="#DC2626" empty="No domains denied." />
            </Section>
            <Section title="Irreversible verb policy">
              <div className="flex flex-wrap gap-1.5">
                {data.irreversible_verbs.map((v) => (
                  <Badge key={v} variant="dot" size="sm" color="gray">
                    {v}
                  </Badge>
                ))}
              </div>
              <p className="text-[12px] text-muted-foreground">
                Steps whose button matches these verbs need verified pre-conditions or your approval.
              </p>
            </Section>
            <Section title="Tool access">
              <ul className="flex flex-col divide-y divide-border">
                {data.tools.map((tool) => {
                  const badge = TOOL_BADGE[tool.status];
                  return (
                    <li key={tool.id} className="flex items-center justify-between gap-3 py-2 first:pt-0 last:pb-0">
                      <div className="flex min-w-0 flex-col">
                        <span className="text-[13px] text-foreground">{tool.name}</span>
                        <span className="font-mono-ui truncate text-[11px] text-muted-foreground">{tool.scope}</span>
                      </div>
                      <Badge color={badge.color} variant="solid" size="sm">
                        {badge.label}
                      </Badge>
                    </li>
                  );
                })}
              </ul>
            </Section>
          </div>

          <div className="flex min-w-0 flex-col gap-3">
            <h2 className="text-[13px] font-medium text-foreground">What has it touched?</h2>
            <TabsSubtle selectedIndex={kindIndex} onSelect={setKindIndex} idPrefix="audit-kind">
              <TabsSubtleItem index={0} label="All" />
              {KINDS.map((k, i) => (
                <TabsSubtleItem key={k} index={i + 1} label={k} />
              ))}
            </TabsSubtle>

            {audit.length === 0 ? (
              <EmptyState
                title="No audit entries yet"
                description="Start a run to see navigation, reads, writes and approvals appear here, newest first."
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Time</TableHead>
                    <TableHead>Kind</TableHead>
                    <TableHead>Detail</TableHead>
                    <TableHead>Run</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {entries.length === 0 ? (
                    <TableEmpty columns={4} title="No entries of this kind" description="Choose another filter." />
                  ) : (
                    entries.map((e, index) => {
                      const run = runs[e.run_id];
                      return (
                        <TableRow key={`${e.ts}-${e.run_id}-${index}`} index={index}>
                          <TableCell className="font-mono-ui whitespace-nowrap text-[12px]">{formatTime(e.ts)}</TableCell>
                          <TableCell>
                            <Badge color={KIND_BADGE[e.kind]} variant="solid" size="sm">
                              {e.kind}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-[12px]">
                            {e.detail}
                            {e.target ? <span className="font-mono-ui ml-1.5 text-muted-foreground">{e.target}</span> : null}
                          </TableCell>
                          <TableCell className="font-mono-ui text-[12px]">
                            {run ? (
                              <Link
                                to={`/traces/${encodeURIComponent(run.task_id)}?run=${encodeURIComponent(e.run_id)}`}
                                className="rounded-[4px] underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4F46E5]/40"
                              >
                                {e.run_id.slice(0, 8)}
                              </Link>
                            ) : (
                              e.run_id.slice(0, 8)
                            )}
                          </TableCell>
                        </TableRow>
                      );
                    })
                  )}
                </TableBody>
              </Table>
            )}
          </div>
        </div>
      ) : null}
    </>
  );
}
