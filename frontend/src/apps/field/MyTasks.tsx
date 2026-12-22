import { useState } from "react";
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
import { StatusBadge } from "../../components/StatusBadge";

function TaskCard({ task, onChanged }: { task: MyTaskItem; onChanged: () => void }) {
  const [blockerText, setBlockerText] = useState(task.blocker_reason ?? "");
  const [showBlockerForm, setShowBlockerForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: evidence } = useQuery<EvidenceItem[]>({
    queryKey: ["task-evidence", task.id],
    queryFn: () => fetchTaskEvidence(task.id),
  });

  async function changeStatus(status: string, reason?: string) {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      await updateTaskStatus(task.id, { status, blocker_reason: reason });
      setShowBlockerForm(false);
      setMsg(`Updated status to ${status.replace(/_/g, " ")}.`);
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
      const kind = file.type.startsWith("image/") ? "photo" : "document";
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

      {msg && <div className="text-xs text-emerald-700">{msg}</div>}
      {err && <div className="text-xs text-red-700">{err}</div>}

      <div className="grid grid-cols-3 gap-2">
        <button
          disabled={busy || task.status === "in_progress"}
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
          disabled={busy || task.status === "done"}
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
            Submit Blocker
          </button>
        </div>
      )}

      <div className="pt-2 border-t border-slate-200 space-y-2">
        <label className="block text-xs font-medium text-slate-700">
          Attach Photo / Document Evidence
          <input
            type="file"
            accept="image/*,.pdf,.txt"
            disabled={busy}
            onChange={(e) => void handleFileUpload(e.target.files?.[0])}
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

  const { data: tasks, isLoading, error } = useQuery({
    queryKey: ["my-tasks", user?.id],
    queryFn: fetchMyTasks,
    enabled: Boolean(user),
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
      <div>
        <h1 className="text-xl font-semibold text-slate-900">My Tasks</h1>
        <p className="text-xs text-slate-600">
          {user.name} · {user.office_name}
        </p>
      </div>

      {isLoading && <div className="text-sm text-slate-500">Loading your tasks...</div>}
      {error && (
        <div className="p-3 rounded bg-red-50 border border-red-200 text-sm text-red-700">
          {error instanceof Error ? error.message : "Failed to load tasks."}
        </div>
      )}
      {!isLoading && (tasks?.length ?? 0) === 0 && (
        <div className="bg-white border border-slate-200 rounded-md p-6 text-sm text-slate-500 text-center">
          No tasks are currently assigned to you.
        </div>
      )}

      {(tasks ?? []).map((task) => (
        <TaskCard
          key={task.id}
          task={task}
          onChanged={() => {
            void queryClient.invalidateQueries({ queryKey: ["my-tasks"] });
            void queryClient.invalidateQueries({ queryKey: ["task-evidence", task.id] });
            void queryClient.invalidateQueries({ queryKey: ["flags"] });
            void queryClient.invalidateQueries({ queryKey: ["works"] });
          }}
        />
      ))}
    </div>
  );
}
