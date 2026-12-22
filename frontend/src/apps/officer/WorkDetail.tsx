import { FormEvent, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  addTask,
  approveWork,
  createFileReference,
  deleteTask,
  fetchAudit,
  fetchDepartments,
  fetchFileReferences,
  fetchFlags,
  fetchOfficers,
  fetchProposal,
  fetchWorkDetail,
  patchTask,
  proposeWork,
  publishWork,
  resolveFileReference,
} from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { StatusBadge } from "../../components/StatusBadge";
import { TaskGraph } from "../../components/TaskGraph";
import { auditActionLabel, categoryLabel, flagReasonLabel } from "../../lib/labels";

export default function WorkDetail() {
  const { id } = useParams();
  const workId = Number(id);
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [actionError, setActionError] = useState<string | null>(null);
  const [newTitle, setNewTitle] = useState("");
  const [newDeptId, setNewDeptId] = useState("");
  const [newOwnerId, setNewOwnerId] = useState("");
  const [newDays, setNewDays] = useState(5);
  const [newDeps, setNewDeps] = useState<number[]>([]);
  const [efileNum, setEfileNum] = useState("");
  const [efileSince, setEfileSince] = useState(new Date().toISOString().slice(0, 10));
  const [efileDecision, setEfileDecision] = useState("");
  const [publishDelayReason, setPublishDelayReason] = useState("");
  const [publishedMsg, setPublishedMsg] = useState<string | null>(null);

  const { data: work, isLoading, error } = useQuery({
    queryKey: ["work", workId, user?.id],
    queryFn: () => fetchWorkDetail(workId),
    enabled: Boolean(user && workId),
  });

  const { data: departments } = useQuery({
    queryKey: ["departments", user?.id],
    queryFn: fetchDepartments,
    enabled: Boolean(user),
  });

  const { data: officers } = useQuery({
    queryKey: ["officers", user?.id],
    queryFn: fetchOfficers,
    enabled: Boolean(user),
  });

  const { data: proposal } = useQuery({
    queryKey: ["proposal", workId, user?.id],
    queryFn: () => fetchProposal(workId),
    enabled: Boolean(user && work && work.state === "proposed"),
  });

  const { data: flags } = useQuery({
    queryKey: ["flags", workId, user?.id],
    queryFn: () => fetchFlags(workId),
    enabled: Boolean(user && workId),
  });

  const { data: fileRefs } = useQuery({
    queryKey: ["file-refs", workId, user?.id],
    queryFn: () => fetchFileReferences(workId),
    enabled: Boolean(user && workId),
  });

  const { data: auditEvents } = useQuery({
    queryKey: ["audit", work?.code, user?.id],
    queryFn: () => fetchAudit(`work:${work!.code}`),
    enabled: Boolean(
      user && work && ["authority", "dept_head", "coordinator"].includes(user.role)
    ),
  });

  if (!user) {
    return (
      <section className="bg-white border border-slate-200 rounded-md p-6">
        <p className="text-sm text-slate-600">Select an officer using the role switcher to inspect this work.</p>
      </section>
    );
  }

  if (isLoading) return <div className="text-sm text-slate-500">Loading work detail...</div>;
  if (error || !work) {
    return (
      <div className="bg-red-50 border border-red-200 rounded p-4 text-sm text-red-700">
        {error instanceof Error ? error.message : "Work not found."}
      </div>
    );
  }

  const isAuthority = user.role === "authority";
  const isEditable = isAuthority && (work.state === "draft" || work.state === "proposed");

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["work", workId] });
    await queryClient.invalidateQueries({ queryKey: ["proposal", workId] });
    await queryClient.invalidateQueries({ queryKey: ["flags", workId] });
    await queryClient.invalidateQueries({ queryKey: ["file-refs", workId] });
    await queryClient.invalidateQueries({ queryKey: ["audit", work?.code] });
    await queryClient.invalidateQueries({ queryKey: ["works"] });
  }

  async function handlePropose() {
    setActionError(null);
    try {
      await proposeWork(workId);
      await refresh();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to generate proposal.");
    }
  }

  async function handleAddTask(e: FormEvent) {
    e.preventDefault();
    setActionError(null);
    if (!newDeptId) return;
    try {
      await addTask(workId, {
        title: newTitle,
        department_id: Number(newDeptId),
        owner_id: newOwnerId ? Number(newOwnerId) : null,
        planned_days: Number(newDays),
        depends_on_task_ids: newDeps,
      });
      setNewTitle("");
      setNewDays(5);
      setNewDeps([]);
      await refresh();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to add task.");
    }
  }

  async function handleApprove() {
    setActionError(null);
    try {
      await approveWork(workId);
      await refresh();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to approve work.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-md p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Link to="/officer" className="text-xs text-blue-700 hover:underline">
                ← Dashboard
              </Link>
              <span className="text-xs font-mono text-slate-500">{work.code}</span>
              <StatusBadge value={work.state} />
            </div>
            <h1 className="text-2xl font-semibold text-slate-900">{work.title}</h1>
            <p className="text-sm text-slate-600 mt-1">
              Block: <strong>{work.block}</strong> · Category:{" "}
              <strong>{categoryLabel(work.category)}</strong> · Priority:{" "}
              <strong>P{work.priority}</strong>
            </p>
          </div>
          <div className="text-right space-y-1">
            {(() => {
              const targetMs = new Date(`${work.target_date}T00:00:00Z`).getTime();
              const projMs = work.projected_finish_date
                ? new Date(`${work.projected_finish_date}T00:00:00Z`).getTime()
                : null;
              const diffDays =
                projMs !== null ? Math.round((projMs - targetMs) / 86_400_000) : null;
              return (
                <>
                  <div className="text-xs text-slate-500">
                    <span
                      tabIndex={0}
                      title="the date the authority asked for"
                      aria-label="Target Date: the date the authority asked for"
                      className="underline decoration-dotted cursor-help"
                    >
                      Target Date
                    </span>
                    : <strong className="text-slate-900">{work.target_date}</strong>
                  </div>
                  <div className="text-xs text-slate-500">
                    <span
                      tabIndex={0}
                      title="the finish date this plan delivers"
                      aria-label="Projected Finish: the finish date this plan delivers"
                      className="underline decoration-dotted cursor-help"
                    >
                      Projected Finish
                    </span>
                    :{" "}
                    <strong
                      className={
                        diffDays !== null && diffDays > 0 ? "text-red-700" : "text-emerald-700"
                      }
                    >
                      {work.projected_finish_date ?? "—"}
                    </strong>
                  </div>
                  {diffDays !== null && (
                    <div
                      data-testid="schedule-buffer"
                      className={`text-xs font-medium ${
                        diffDays > 0 ? "text-red-700" : "text-emerald-700"
                      }`}
                    >
                      {diffDays > 0
                        ? `Over target by ${diffDays} ${diffDays === 1 ? "day" : "days"}`
                        : diffDays < 0
                        ? `Buffer: ${Math.abs(diffDays)} ${Math.abs(diffDays) === 1 ? "day" : "days"}`
                        : "On target (0 days buffer)"}
                    </div>
                  )}
                </>
              );
            })()}
            {isAuthority && work.state === "draft" && (
              <button
                onClick={handlePropose}
                className="mt-2 bg-slate-900 text-white text-sm font-medium px-4 py-1.5 rounded hover:bg-slate-800"
              >
                Generate Proposal from Template
              </button>
            )}
            {isAuthority && work.state === "proposed" && (
              <button
                onClick={handleApprove}
                className="mt-2 bg-emerald-700 text-white text-sm font-medium px-4 py-1.5 rounded hover:bg-emerald-800"
              >
                Approve Plan
              </button>
            )}
          </div>
        </div>
      </div>

      {actionError && (
        <div className="p-3 rounded border border-red-200 bg-red-50 text-sm text-red-700">
          {actionError}
        </div>
      )}

      {publishedMsg && (
        <div className="p-3 rounded border border-emerald-200 bg-emerald-50 text-sm text-emerald-800 flex flex-wrap justify-between gap-2">
          <span>{publishedMsg}</span>
          <Link to={`/public/works/${work.code}`} className="font-medium underline">
            Open Public Page →
          </Link>
        </div>
      )}

      {isAuthority && (
        <section className="bg-white border border-slate-200 rounded-md p-4 flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[240px]">
            <label htmlFor="delay-reason-input" className="block text-xs font-medium text-slate-700 mb-1">
              Approved Delay Reason (optional, cleared for public release)
            </label>
            <input
              id="delay-reason-input"
              type="text"
              value={publishDelayReason}
              onChange={(e) => setPublishDelayReason(e.target.value)}
              placeholder={work.approved_delay_reason || "e.g. Extended due to site clearance delay"}
              className="w-full border border-slate-300 rounded px-2.5 py-1.5 text-sm"
            />
          </div>
          <button
            type="button"
            onClick={async () => {
              setActionError(null);
              setPublishedMsg(null);
              try {
                await publishWork(work.id, publishDelayReason || undefined);
                setPublishedMsg(`Published cleared snapshot for ${work.code}.`);
                await refresh();
              } catch (err) {
                setActionError(err instanceof Error ? err.message : "Publish failed.");
              }
            }}
            className="bg-blue-700 text-white text-sm font-medium px-4 py-1.5 rounded hover:bg-blue-800"
          >
            Publish to Public Portal
          </button>
          <Link
            to={`/public/works/${work.code}`}
            className="text-sm text-blue-700 border border-blue-200 px-3 py-1.5 rounded hover:bg-blue-50"
          >
            View Public Page
          </Link>
        </section>
      )}

      {work.state === "proposed" && proposal?.schedule_warning && (
        <div className="p-3 rounded border border-amber-300 bg-amber-50 text-sm text-amber-900">
          <strong>Schedule warning:</strong> {proposal.schedule_warning.message}
        </div>
      )}

      <section className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-slate-900">Task Dependency Graph</h2>
          <p className="text-xs text-slate-600">
            Amber outline = critical path: the longest chain of dependent tasks. A delay here
            moves the finish date. Slack = days a task can slip without delaying the work.
          </p>
        </div>
        <TaskGraph tasks={work.tasks} dependencies={work.dependencies} />
      </section>

      <section className="bg-white border border-slate-200 rounded-md">
        <div className="p-4 border-b border-slate-200">
          <h2 className="text-base font-semibold text-slate-900">Tasks ({work.tasks.length})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Task</th>
                <th className="px-4 py-2.5">Department</th>
                <th className="px-4 py-2.5">Owner</th>
                <th className="px-4 py-2.5">Days</th>
                <th className="px-4 py-2.5">Deadline</th>
                <th className="px-4 py-2.5">Depends On</th>
                <th className="px-4 py-2.5">Status</th>
                {isEditable && <th className="px-4 py-2.5">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {work.tasks.map((task) => {
                const depTitles = task.depends_on_task_ids
                  .map((depId) => work.tasks.find((t) => t.id === depId)?.title)
                  .filter(Boolean);
                return (
                  <tr key={task.id}>
                    <td className="px-4 py-3 font-medium">
                      {task.title}
                      {task.is_critical ? (
                        <span
                          tabIndex={0}
                          title="Critical path: delaying this task moves the work finish date."
                          className="ml-2 text-[10px] uppercase bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded cursor-help"
                        >
                          Critical
                        </span>
                      ) : (
                        <span
                          tabIndex={0}
                          title={`This task can slip ${task.slack_days} ${task.slack_days === 1 ? "day" : "days"} without delaying the work.`}
                          className="ml-2 text-[10px] bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded cursor-help"
                        >
                          +{task.slack_days}d slack
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">{task.department_name}</td>
                    <td className="px-4 py-3 text-xs">
                      {isEditable ? (
                        <select
                          aria-label={`Owner for ${task.title}`}
                          value={task.owner_id ?? ""}
                          onChange={async (e) => {
                            setActionError(null);
                            try {
                              await patchTask(task.id, {
                                owner_id: e.target.value ? Number(e.target.value) : null,
                              });
                              await refresh();
                            } catch (err) {
                              setActionError(err instanceof Error ? err.message : "Update failed");
                            }
                          }}
                          className="border border-slate-300 rounded px-2 py-1 text-xs bg-white"
                        >
                          <option value="">Unassigned</option>
                          {(officers ?? []).map((o) => (
                            <option key={o.id} value={o.id}>
                              {o.name} ({o.department_name ?? o.role})
                            </option>
                          ))}
                        </select>
                      ) : (
                        task.owner_name ?? "Unassigned"
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">{task.planned_days}d</td>
                    <td className="px-4 py-3 text-xs whitespace-nowrap">
                      {isEditable ? (
                        <input
                          type="date"
                          aria-label={`Deadline for ${task.title}`}
                          value={task.deadline ?? ""}
                          onChange={async (e) => {
                            setActionError(null);
                            try {
                              await patchTask(task.id, {
                                deadline: e.target.value || null,
                              });
                              await refresh();
                            } catch (err) {
                              setActionError(err instanceof Error ? err.message : "Update failed");
                            }
                          }}
                          className="border border-slate-300 rounded px-2 py-1 text-xs"
                        />
                      ) : (
                        task.deadline ?? task.earliest_finish ?? "—"
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {depTitles.join(", ") || "—"}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={task.status} />
                    </td>
                    {isEditable && (
                      <td className="px-4 py-3">
                        <button
                          onClick={async () => {
                            setActionError(null);
                            try {
                              await deleteTask(task.id);
                              await refresh();
                            } catch (err) {
                              setActionError(err instanceof Error ? err.message : "Delete failed");
                            }
                          }}
                          className="text-xs text-red-700 hover:underline"
                        >
                          Remove
                        </button>
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {isEditable && (
          <form onSubmit={handleAddTask} className="p-4 border-t border-slate-200 bg-slate-50 space-y-3">
            <h3 className="text-sm font-semibold text-slate-800">Add Task</h3>
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <input
                required
                placeholder="Task title"
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
              />
              <select
                required
                value={newDeptId}
                onChange={(e) => setNewDeptId(e.target.value)}
                className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
              >
                <option value="">Department</option>
                {(departments ?? []).map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
              <select
                value={newOwnerId}
                onChange={(e) => setNewOwnerId(e.target.value)}
                className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
              >
                <option value="">Owner (optional)</option>
                {(officers ?? []).map((o) => (
                  <option key={o.id} value={o.id}>{o.name}</option>
                ))}
              </select>
              <div className="flex gap-2">
                <input
                  type="number"
                  min={1}
                  value={newDays}
                  onChange={(e) => setNewDays(Number(e.target.value))}
                  className="w-20 border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
                />
                <button
                  type="submit"
                  className="flex-1 bg-slate-900 text-white text-sm font-medium px-3 py-1.5 rounded hover:bg-slate-800"
                >
                  Add
                </button>
              </div>
            </div>
            {work.tasks.length > 0 && (
              <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                <span>Depends on:</span>
                {work.tasks.map((t) => (
                  <label key={t.id} className="inline-flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={newDeps.includes(t.id)}
                      onChange={(e) =>
                        setNewDeps((prev) =>
                          e.target.checked ? [...prev, t.id] : prev.filter((x) => x !== t.id)
                        )
                      }
                    />
                    {t.title}
                  </label>
                ))}
              </div>
            )}
          </form>
        )}
      </section>

      {work.state === "proposed" && proposal && (
        <section className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Suggested Owners & Plain-Language Reasons
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Routing only proposes. Select an owner for each task, adjust any deadline, and click
              <strong> Approve Plan</strong> to assign.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {proposal.tasks.map((pt) => (
              <div key={pt.task_id} className="border border-slate-200 rounded p-3 space-y-2 bg-slate-50">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-medium text-sm text-slate-900">{pt.title}</div>
                    <div className="text-xs text-slate-500">
                      {pt.department_name} · Due {pt.deadline ?? "TBD"}
                    </div>
                  </div>
                  {pt.is_critical && (
                    <span className="text-[10px] uppercase bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded">
                      Critical
                    </span>
                  )}
                </div>
                {pt.candidates.length === 0 ? (
                  <p className="text-xs text-amber-800">
                    No active eligible officers available in this department/block.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {pt.candidates.map((cand, idx) => {
                      const isSelected = pt.owner_id === cand.officer_id;
                      return (
                        <div
                          key={cand.officer_id}
                          className={`border rounded p-2 text-xs bg-white ${
                            isSelected ? "border-emerald-600 ring-1 ring-emerald-200" : "border-slate-200"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <div>
                              <div className="font-medium text-slate-900">
                                {idx === 0 ? "★ " : ""}
                                {cand.name}
                              </div>
                              <div className="text-[11px] text-slate-500">{cand.designation}</div>
                            </div>
                            {isAuthority && (
                              <button
                                onClick={async () => {
                                  setActionError(null);
                                  try {
                                    await patchTask(pt.task_id, { owner_id: cand.officer_id });
                                    await refresh();
                                  } catch (err) {
                                    setActionError(err instanceof Error ? err.message : "Assign failed");
                                  }
                                }}
                                className={`px-2 py-1 rounded text-[11px] font-medium ${
                                  isSelected
                                    ? "bg-emerald-700 text-white"
                                    : "bg-slate-900 text-white hover:bg-slate-700"
                                }`}
                              >
                                {isSelected ? "Selected" : "Choose"}
                              </button>
                            )}
                          </div>
                          <ul className="mt-1.5 flex flex-wrap gap-1">
                            {cand.explanation.map((reason) => (
                              <li
                                key={reason}
                                className="bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded text-[10px]"
                              >
                                {reason}
                              </li>
                            ))}
                          </ul>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {(flags?.length ?? 0) > 0 && (
        <section className="bg-red-50 border border-red-200 rounded-md p-4 space-y-2">
          <h2 className="text-sm font-semibold text-red-900">Open Flags ({flags!.length})</h2>
          <ul className="space-y-1.5 text-xs text-red-900">
            {flags!.map((flag) => (
              <li key={flag.id} className="bg-white border border-red-200 rounded p-2.5 flex flex-wrap justify-between gap-2">
                <div>
                  <span className="font-semibold text-[11px] bg-red-100 px-1.5 py-0.5 rounded mr-2">
                    {flagReasonLabel(flag.reason_code)}
                  </span>
                  {flag.reason_text}
                </div>
                <span className="text-[11px] text-slate-600 whitespace-nowrap">
                  {flag.responsible_office_name} · L{flag.escalation_level} ({flag.escalation_label})
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
        <h2 className="text-base font-semibold text-slate-900">e-Office File References</h2>
        {(fileRefs?.length ?? 0) === 0 ? (
          <p className="text-sm text-slate-500">No linked file references yet.</p>
        ) : (
          <ul className="divide-y divide-slate-200 text-xs">
            {(fileRefs ?? []).map((ref) => (
              <li key={ref.id} className="py-2 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-semibold text-slate-900">{ref.efile_number}</span>
                  <span className="ml-2 text-slate-600">{ref.decision_required}</span>
                  <span className="ml-2 text-slate-500">(since {ref.pending_since})</span>
                </div>
                {ref.resolved_at ? (
                  <span className="text-emerald-700 font-medium">Resolved</span>
                ) : (
                  ["authority", "dept_head", "coordinator"].includes(user.role) && (
                    <button
                      onClick={async () => {
                        await resolveFileReference(ref.id);
                        await refresh();
                      }}
                      className="text-xs border border-slate-300 rounded px-2 py-1 hover:bg-slate-50"
                    >
                      Mark Resolved
                    </button>
                  )
                )}
              </li>
            ))}
          </ul>
        )}
        {["authority", "dept_head", "coordinator"].includes(user.role) && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await createFileReference(workId, {
                efile_number: efileNum,
                pending_since: efileSince,
                decision_required: efileDecision,
              });
              setEfileNum("");
              setEfileDecision("");
              await refresh();
            }}
            className="grid grid-cols-1 sm:grid-cols-4 gap-2 pt-2 border-t border-slate-200"
          >
            <input
              required
              placeholder="e-File number"
              value={efileNum}
              onChange={(e) => setEfileNum(e.target.value)}
              className="border border-slate-300 rounded px-2 py-1.5 text-xs"
            />
            <input
              required
              type="date"
              value={efileSince}
              onChange={(e) => setEfileSince(e.target.value)}
              className="border border-slate-300 rounded px-2 py-1.5 text-xs"
            />
            <input
              required
              placeholder="Decision required"
              value={efileDecision}
              onChange={(e) => setEfileDecision(e.target.value)}
              className="border border-slate-300 rounded px-2 py-1.5 text-xs"
            />
            <button
              type="submit"
              className="bg-slate-900 text-white text-xs font-medium px-3 py-1.5 rounded hover:bg-slate-800"
            >
              Link File
            </button>
          </form>
        )}
      </section>

      {["authority", "dept_head", "coordinator"].includes(user.role) && (
        <section className="bg-white border border-slate-200 rounded-md p-5">
          <h2 className="text-base font-semibold text-slate-900 mb-3">Audit Trail (Append-Only)</h2>
          {(auditEvents?.length ?? 0) === 0 ? (
            <p className="text-sm text-slate-500">No audit events recorded for this work yet.</p>
          ) : (
            <ul className="divide-y divide-slate-200 text-xs">
              {(auditEvents ?? []).map((ev) => (
                <li key={ev.id} className="py-2 flex flex-wrap justify-between gap-2">
                  <div>
                    <span className="font-semibold text-slate-800">{auditActionLabel(ev.action)}</span>
                    {ev.reason && <span className="ml-2 text-slate-600">— {ev.reason}</span>}
                  </div>
                  <span className="text-slate-500">
                    Actor #{ev.actor_id ?? "system"} · {new Date(ev.created_at).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
