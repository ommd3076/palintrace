import { useEffect, useState } from "react";
import { TabsSubtle, TabsSubtleItem } from "@/components/ui/tabs-subtle";
import { Banner, BannerDescription, BannerTitle } from "@/components/ui/banner";
import { PageHeader } from "@/components/shell/PageHeader";
import { listTasks } from "@/api/client";
import type { TaskInfo } from "@/api/types";
import { useDrift, useInbox, useSelectedRunId } from "@/api/store";
import { Board } from "./inbox/Board";
import { DispatchBar } from "./inbox/DispatchBar";
import { ListView } from "./inbox/ListView";
import { useRunActions } from "./inbox/useRunActions";

export function Inbox() {
  const inbox = useInbox();
  const [selectedId, setSelectedId] = useSelectedRunId();
  const [drift] = useDrift();
  const [view, setView] = useState(0);
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const { busyId, error, dispatch, approve, abort, clearError } = useRunActions();

  useEffect(() => {
    listTasks()
      .then(setTasks)
      .catch((err: unknown) => setLoadError(err instanceof Error ? err.message : "Could not load tasks"));
  }, []);

  const allRuns = [...inbox.needsYou, ...inbox.running, ...inbox.done];
  const message = error ?? loadError;

  const onDispatch = async (input: Parameters<typeof dispatch>[0]) => {
    clearError();
    const run = await dispatch(input);
    if (run) {
      setSelectedId(run.run_id);
    }
  };

  return (
    <>
      <PageHeader
        title="Agent Inbox"
        description="Runs that need you, runs in progress, and finished runs."
        actions={
          <TabsSubtle selectedIndex={view} onSelect={setView} idPrefix="inbox-view">
            <TabsSubtleItem index={0} label="Board" />
            <TabsSubtleItem index={1} label="List" />
          </TabsSubtle>
        }
      />

      <div className="flex flex-col gap-5">
        <DispatchBar
          tasks={tasks}
          defaultDrift={drift}
          onDispatch={onDispatch}
        />

        {message ? (
          <Banner status="error">
            <BannerTitle>Request failed</BannerTitle>
            <BannerDescription>{message}</BannerDescription>
          </Banner>
        ) : null}

        {view === 0 ? (
          <Board
            inbox={inbox}
            selectedId={selectedId}
            busyId={busyId}
            onSelect={setSelectedId}
            onApprove={(id, decision) => {
              void approve(id, decision);
            }}
            onStop={(id) => {
              void abort(id);
            }}
          />
        ) : (
          <ListView
            rows={allRuns}
            onSelect={setSelectedId}
          />
        )}
      </div>
    </>
  );
}
