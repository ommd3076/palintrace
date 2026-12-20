import { Breadcrumb, BreadcrumbItem, BreadcrumbLink, BreadcrumbList, BreadcrumbPage } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { useLocation } from "react-router-dom";

interface TopBarProps {
  onOpenSettings: () => void;
}

function crumbsFor(pathname: string): { label: string; to?: string }[] {
  if (pathname === "/" || pathname === "") return [{ label: "Agents" }, { label: "Agent Inbox" }];
  if (pathname.startsWith("/traces")) {
    const parts = pathname.split("/").filter(Boolean);
    return parts.length > 1
      ? [{ label: "Agents", to: "/" }, { label: "Traces", to: "/traces" }, { label: decodeURIComponent(parts[1]) }]
      : [{ label: "Agents", to: "/" }, { label: "Traces" }];
  }
  if (pathname.startsWith("/bench")) return [{ label: "Agents", to: "/" }, { label: "Benchmark" }];
  if (pathname.startsWith("/permissions")) return [{ label: "Agents", to: "/" }, { label: "Permissions" }];
  return [{ label: "Agents", to: "/" }];
}

export function TopBar({ onOpenSettings }: TopBarProps) {
  const { pathname } = useLocation();
  const crumbs = crumbsFor(pathname);

  return (
    <div className="flex h-11 shrink-0 items-center justify-between border-b border-border bg-card px-5">
      <Breadcrumb>
        <BreadcrumbList>
          {crumbs.map((c, i) => {
            const last = i === crumbs.length - 1;
            return (
              <BreadcrumbItem key={`${c.label}-${i}`}>
                {last || !c.to ? (
                  <BreadcrumbPage>{c.label}</BreadcrumbPage>
                ) : (
                  <BreadcrumbLink href={c.to}>{c.label}</BreadcrumbLink>
                )}
              </BreadcrumbItem>
            );
          })}
        </BreadcrumbList>
      </Breadcrumb>
      <Button variant="ghost" size="sm" onClick={onOpenSettings} aria-label="Open BYOK settings">
        Settings
      </Button>
    </div>
  );
}
