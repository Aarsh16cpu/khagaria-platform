import { useCallback, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  EvidenceItem,
  fetchMyTasks,
  fetchTaskEvidence,
  MyTaskItem,
  updateTaskStatus,
  uploadTaskEvidence,
} from "../../lib/api";
import { useAuth } from "../../lib/auth";
import {
  enqueueAction,
  flushOfflineQueue,
  listQueuedActions,
  QueuedAction,
} from "../../lib/offlineQueue";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";
import { statusLabel } from "../../lib/labels";

function TaskCard({
  task,
  isOffline,
  onChanged,
  onQueued,
}: {
  task: MyTaskItem;
  isOffline: boolean;
  onChanged: () => void;
  onQueued: (message: string) => void;
}) {
  const [blockerText, setBlockerText] = useState(task.blocker_reason ?? "");
  const [showBlockerForm, setShowBlockerForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: evidence } = useQuery<EvidenceItem[]>({
    queryKey: ["task-evidence", task.id],
    queryFn: () => fetchTaskEvidence(task.id),
    enabled: !isOffline,
  });

  async function changeStatus(status: string, reason?: string) {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      if (isOffline) {
        await enqueueAction({
          kind: "status",
          taskId: task.id,
          taskTitle: task.title,
          status,
          blockerReason: reason,
        });
        setShowBlockerForm(false);
        const queuedMsg = `Queued offline: set "${task.title}" to ${statusLabel(status)}.`;
        setMsg(queuedMsg);
        onQueued(queuedMsg);
        return;
      }
      await updateTaskStatus(task.id, { status, blocker_reason: reason });
      setShowBlockerForm(false);
      setMsg(`Updated status to ${statusLabel(status)}.`);
      onChanged();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to update task.");
    } finally {
      setBusy(false);
    }
  }

  async function handleFileUpload(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const kind: "photo" | "document" = file.type.startsWith("image/") ? "photo" : "document";
      if (isOffline) {
        await enqueueAction({
          kind: "evidence",
          taskId: task.id,
          taskTitle: task.title,
          evidenceKind: kind,
          fileName: file.name,
          mimeType: file.type || "application/octet-stream",
          blob: file,
        });
        const queuedMsg = `Queued offline: attach "${file.name}" to "${task.title}".`;
        setMsg(queuedMsg);
        onQueued(queuedMsg);
        return;
      }
      await uploadTaskEvidence(task.id, file, kind);
      setMsg(`Attached ${file.name}.`);
      onChanged();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="bg-white border border-slate-200 rounded-md p-4 space-y-3 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-[11px] font-mono text-slate-500">
            {task.work_code} · {task.work_block}
          </div>
          <h2 className="font-semibold text-base text-slate-900 leading-snug">{task.title}</h2>
          <div className="text-xs text-slate-600">{task.work_title}</div>
        </div>
        <StatusBadge value={task.status} />
      </div>

      <div className="flex flex-wrap gap-3 text-xs text-slate-600">
        <span>Dept: <strong>{task.department_name}</strong></span>
        <span>Due: <strong>{task.deadline ?? "TBD"}</strong></span>
        <span>Priority: <strong>P{task.work_priority}</strong></span>
      </div>

      {task.blocker_reason && (
        <div className="p-2.5 rounded bg-red-50 border border-red-200 text-xs text-red-800">
          <strong>Active blocker:</strong> {task.blocker_reason}
        </div>
      )}

      {msg && <div className="text-xs text-emerald-700 font-medium">{msg}</div>}
      {err && <ErrorBanner message={err} onDismiss={() => setErr(null)} />}

      <div className="grid grid-cols-3 gap-2">
        <button
          disabled={busy}
          onClick={() => void changeStatus("in_progress")}
          className="text-xs font-medium py-2 px-2 rounded border border-indigo-300 bg-indigo-50 text-indigo-900 disabled:opacity-50"
        >
          In Progress
        </button>
        <button
          disabled={busy}
          onClick={() => setShowBlockerForm((prev) => !prev)}
          className="text-xs font-medium py-2 px-2 rounded border border-red-300 bg-red-50 text-red-900 disabled:opacity-50"
        >
          Raise Blocker
        </button>
        <button
          disabled={busy}
          onClick={() => void changeStatus("done")}
          className="text-xs font-medium py-2 px-2 rounded border border-emerald-300 bg-emerald-50 text-emerald-900 disabled:opacity-50"
        >
          Mark Done
        </button>
      </div>

      {showBlockerForm && (
        <div className="space-y-2 pt-2 border-t border-slate-200">
          <textarea
            rows={2}
            value={blockerText}
            onChange={(e) => setBlockerText(e.target.value)}
            placeholder="Describe the blocker clearly..."
            className="w-full border border-slate-300 rounded px-2.5 py-1.5 text-sm"
          />
          <button
            disabled={busy || !blockerText.trim()}
            onClick={() => void changeStatus("blocked", blockerText.trim())}
            className="w-full bg-red-700 text-white text-xs font-medium py-2 rounded hover:bg-red-800 disabled:opacity-50"
          >
            {isOffline ? "Queue Blocker Offline" : "Submit Blocker"}
          </button>
        </div>
      )}

      <div className="pt-2 border-t border-slate-200 space-y-2">
        <label className="block text-xs font-medium text-slate-700">
          Attach Photo / Document Evidence {isOffline ? "(will queue offline)" : ""}
          <input
            type="file"
            accept="image/*,.pdf,.txt"
            disabled={busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              void handleFileUpload(file);
              e.target.value = "";
            }}
            className="mt-1 block w-full text-xs text-slate-600 file:mr-2 file:py-1.5 file:px-3 file:rounded file:border file:border-slate-300 file:text-xs file:bg-slate-50"
          />
        </label>
        {(evidence?.length ?? 0) > 0 && (
          <ul className="space-y-1 text-xs text-slate-600">
            {evidence!.map((ev) => (
              <li key={ev.id} className="flex justify-between gap-2 bg-slate-50 rounded px-2 py-1">
                <span className="truncate">
                  {ev.kind === "photo" ? "Photo" : "Doc"}: {ev.original_filename}
                </span>
                <span className="text-[10px] text-slate-500 whitespace-nowrap">
                  {new Date(ev.captured_at).toLocaleDateString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </article>
  );
}

export default function MyTasks() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [browserOffline, setBrowserOffline] = useState(!navigator.onLine);
  const [simulateOffline, setSimulateOffline] = useState(false);
  const [queue, setQueue] = useState<QueuedAction[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [syncErrors, setSyncErrors] = useState<string[]>([]);

  const isOffline = browserOffline || simulateOffline;

  const refreshQueue = useCallback(async () => {
    try {
      const items = await listQueuedActions();
      setQueue(items);
    } catch {
      // IndexedDB unavailable in restricted mode; leave queue empty.
    }
  }, []);

  const refreshServerData = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: ["my-tasks"] });
    await queryClient.invalidateQueries({ queryKey: ["task-evidence"] });
    await queryClient.invalidateQueries({ queryKey: ["flags"] });
    await queryClient.invalidateQueries({ queryKey: ["works"] });
  }, [queryClient]);

  const runSync = useCallback(async () => {
    if (syncing) return;
    const current = await listQueuedActions().catch(() => []);
    if (current.length === 0) {
      setQueue([]);
      return;
    }
    setSyncing(true);
    setSyncErrors([]);
    try {
      const result = await flushOfflineQueue();
      await refreshQueue();
      if (result.synced > 0) {
        setSyncMessage(`Synced ${result.synced} queued update(s) successfully.`);
        await refreshServerData();
      }
      if (result.errors.length > 0) {
        setSyncErrors(result.errors);
      }
    } finally {
      setSyncing(false);
    }
  }, [refreshQueue, refreshServerData, syncing]);

  useEffect(() => {
    void refreshQueue();
  }, [refreshQueue]);

  useEffect(() => {
    function handleOnline() {
      setBrowserOffline(false);
      if (!simulateOffline) {
        void runSync();
      }
    }
    function handleOffline() {
      setBrowserOffline(true);
    }
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, [runSync, simulateOffline]);

  const { data: tasks, isLoading, error } = useQuery({
    queryKey: ["my-tasks", user?.id],
    queryFn: fetchMyTasks,
    enabled: Boolean(user),
    staleTime: isOffline ? Infinity : 10_000,
  });

  if (!user) {
    return (
      <section className="max-w-lg mx-auto bg-white border border-slate-200 rounded-md p-6">
        <h1 className="text-xl font-semibold mb-2">My Tasks (Field)</h1>
        <p className="text-sm text-slate-600">
          Select a field officer in the <strong>Act as</strong> role switcher to view and update
          assigned tasks.
        </p>
      </section>
    );
  }

  return (
    <div className="max-w-xl mx-auto space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">My Tasks</h1>
          <p className="text-xs text-slate-600">
            {user.name} · {user.office_name}
          </p>
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-medium bg-white border border-slate-300 rounded px-2.5 py-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={simulateOffline}
            onChange={(e) => {
              const nextOffline = e.target.checked;
              setSimulateOffline(nextOffline);
              setSyncMessage(null);
              if (!nextOffline && !browserOffline) {
                void runSync();
              }
            }}
          />
          <span>Work offline</span>
        </label>
      </div>

      {(isOffline || queue.length > 0) && (
        <section
          aria-live="polite"
          className={`rounded-md border p-3 text-xs space-y-2 ${
            isOffline
              ? "bg-amber-50 border-amber-300 text-amber-950"
              : "bg-blue-50 border-blue-200 text-blue-950"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong>{isOffline ? "Offline mode active" : "Online"}</strong>
              {" · "}
              <span data-testid="offline-queue-count">
                {queue.length} queued offline
              </span>
            </div>
            {!isOffline && queue.length > 0 && (
              <button
                type="button"
                disabled={syncing}
                onClick={() => void runSync()}
                className="bg-slate-900 text-white px-2.5 py-1 rounded text-[11px] font-medium disabled:opacity-60"
              >
                {syncing ? "Syncing..." : "Sync now"}
              </button>
            )}
          </div>
          {queue.length > 0 && (
            <ul className="space-y-1 text-[11px]">
              {queue.map((item) => (
                <li key={item.id} className="bg-white/80 rounded px-2 py-1 border border-slate-200">
                  {item.kind === "status"
                    ? `Status → ${statusLabel(item.status)}: ${item.taskTitle}`
                    : `Evidence (${item.fileName}): ${item.taskTitle}`}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {syncMessage && (
        <div className="p-2.5 rounded border border-emerald-200 bg-emerald-50 text-xs text-emerald-800">
          {syncMessage}
        </div>
      )}
      {syncErrors.map((e) => (
        <ErrorBanner key={e} message={e} />
      ))}

      {isLoading && <LoadingState message="Loading your assigned tasks..." />}
      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : "Failed to load tasks."}
        />
      )}
      {!isLoading && !error && (tasks?.length ?? 0) === 0 && (
        <EmptyState
          title="No tasks assigned"
          description="Tasks approved and assigned to you will appear here for field updates."
        />
      )}

      {(tasks ?? []).map((task) => (
        <TaskCard
          key={task.id}
          task={task}
          isOffline={isOffline}
          onChanged={() => void refreshServerData()}
          onQueued={(m) => {
            setSyncMessage(m);
            void refreshQueue();
          }}
        />
      ))}
    </div>
  );
}
