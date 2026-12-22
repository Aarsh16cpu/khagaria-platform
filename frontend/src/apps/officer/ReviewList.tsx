import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  closeReviewAction,
  fetchOfficers,
  fetchReviewActions,
  fetchReviewList,
  recordReviewDecision,
  ReviewItem,
} from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { StatusBadge } from "../../components/StatusBadge";
import { flagReasonLabel } from "../../lib/labels";

function DecisionForm({
  item,
  officers,
  onSaved,
  onCancel,
}: {
  item: ReviewItem;
  officers: { id: number; name: string; designation: string }[];
  onSaved: (workState: string) => void;
  onCancel: () => void;
}) {
  const [decisionText, setDecisionText] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [newDeadline, setNewDeadline] = useState(item.task_deadline ?? "");
  const [delayReason, setDelayReason] = useState("");
  const [evidenceRequired, setEvidenceRequired] = useState(true);
  const [revisePlan, setRevisePlan] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const action = await recordReviewDecision({
        work_id: item.work_id,
        task_id: item.task_id,
        flag_id: item.flag_id,
        decision_text: decisionText,
        assignee_id: assigneeId ? Number(assigneeId) : null,
        new_deadline: newDeadline || null,
        evidence_required: evidenceRequired,
        approved_delay_reason: delayReason.trim() || null,
        revise_plan: revisePlan,
      });
      onSaved(action.work_state);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Failed to record decision.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="mt-3 p-3 rounded border border-slate-300 bg-slate-50 space-y-3 text-xs">
      <div className="font-semibold text-slate-900">Record Review Decision</div>
      {err && <div className="text-red-700 bg-red-50 border border-red-200 p-2 rounded">{err}</div>}
      <textarea
        required
        rows={2}
        placeholder="Decision summary / instruction..."
        value={decisionText}
        onChange={(e) => setDecisionText(e.target.value)}
        className="w-full border border-slate-300 rounded px-2.5 py-1.5 bg-white"
      />
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <select
          value={assigneeId}
          onChange={(e) => setAssigneeId(e.target.value)}
          className="border border-slate-300 rounded px-2 py-1.5 bg-white"
        >
          <option value="">Keep current owner</option>
          {officers.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name} ({o.designation})
            </option>
          ))}
        </select>
        <input
          type="date"
          value={newDeadline}
          onChange={(e) => setNewDeadline(e.target.value)}
          className="border border-slate-300 rounded px-2 py-1.5 bg-white"
        />
      </div>
      <input
        type="text"
        placeholder="Approved delay reason for public release (optional)"
        value={delayReason}
        onChange={(e) => setDelayReason(e.target.value)}
        className="w-full border border-slate-300 rounded px-2.5 py-1.5 bg-white"
      />
      <div className="flex flex-wrap gap-4">
        <label className="inline-flex items-center gap-1.5">
          <input
            type="checkbox"
            checked={evidenceRequired}
            onChange={(e) => setEvidenceRequired(e.target.checked)}
          />
          Require evidence to close
        </label>
        <label className="inline-flex items-center gap-1.5">
          <input
            type="checkbox"
            checked={revisePlan}
            onChange={(e) => setRevisePlan(e.target.checked)}
          />
          Move work back to &ldquo;proposed&rdquo; for re-approval if plan changes
        </label>
      </div>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="bg-slate-900 text-white px-3 py-1.5 rounded font-medium hover:bg-slate-800 disabled:opacity-60"
        >
          {busy ? "Saving..." : "Save Decision"}
        </button>
        <button type="button" onClick={onCancel} className="border border-slate-300 px-3 py-1.5 rounded bg-white">
          Cancel
        </button>
      </div>
    </form>
  );
}

export default function ReviewList() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [activeFlagId, setActiveFlagId] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const allowed = user && ["authority", "dept_head", "coordinator"].includes(user.role);
  const canDecide = user && ["authority", "dept_head"].includes(user.role);

  const { data: items, isLoading } = useQuery({
    queryKey: ["review-list", user?.id],
    queryFn: fetchReviewList,
    enabled: Boolean(allowed),
  });

  const { data: actions } = useQuery({
    queryKey: ["review-actions", user?.id],
    queryFn: fetchReviewActions,
    enabled: Boolean(allowed),
  });

  const { data: officers } = useQuery({
    queryKey: ["officers", user?.id],
    queryFn: fetchOfficers,
    enabled: Boolean(canDecide),
  });

  if (!allowed) {
    return (
      <section className="bg-white border border-slate-200 rounded-md p-6">
        <h1 className="text-xl font-semibold mb-2">Review Meeting Hub</h1>
        <p className="text-sm text-slate-600">
          Switch to an <strong>Authority</strong>, <strong>Dept Head</strong>, or{" "}
          <strong>Coordinator</strong> role to view the ranked review list.
        </p>
      </section>
    );
  }

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["review-list"] });
    await queryClient.invalidateQueries({ queryKey: ["review-actions"] });
    await queryClient.invalidateQueries({ queryKey: ["flags"] });
    await queryClient.invalidateQueries({ queryKey: ["works"] });
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Review Meeting Hub</h1>
        <p className="text-sm text-slate-600">
          Open flags ranked by days overdue, blocked downstream tasks, and work priority.
        </p>
      </div>

      {notice && (
        <div className="p-3 rounded border border-emerald-200 bg-emerald-50 text-sm text-emerald-800">
          {notice}
        </div>
      )}
      {actionError && (
        <div className="p-3 rounded border border-red-200 bg-red-50 text-sm text-red-700">
          {actionError}
        </div>
      )}

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900">
          Flagged Items ({items?.length ?? 0})
        </h2>
        {isLoading && <p className="text-sm text-slate-500">Running SLA check and ranking...</p>}
        {!isLoading && (items?.length ?? 0) === 0 && (
          <div className="bg-white border border-slate-200 rounded-md p-6 text-sm text-slate-500">
            No open flags require review right now.
          </div>
        )}
        {(items ?? []).map((item, idx) => (
          <article key={item.flag_id} className="bg-white border border-slate-200 rounded-md p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-semibold bg-slate-900 text-white px-2 py-0.5 rounded">
                    #{idx + 1}
                  </span>
                  <Link
                    to={`/officer/works/${item.work_id}`}
                    className="font-mono text-blue-700 hover:underline"
                  >
                    {item.work_code}
                  </Link>
                  <StatusBadge value={item.work_state} />
                  <span className="bg-slate-100 text-slate-800 border border-slate-200 px-2 py-0.5 rounded">
                    {flagReasonLabel(item.reason_code)}
                  </span>
                  <span className="bg-red-50 text-red-800 border border-red-200 px-2 py-0.5 rounded">
                    {item.days_overdue}d overdue
                  </span>
                  <span className="bg-amber-50 text-amber-900 border border-amber-200 px-2 py-0.5 rounded">
                    {item.blocked_downstream_count} downstream blocked
                  </span>
                  <span className="text-slate-600">P{item.work_priority}</span>
                </div>
                <div className="font-semibold text-slate-900">
                  {item.work_title}
                  {item.task_title ? ` — ${item.task_title}` : ""}
                </div>
                <p className="text-sm text-slate-700">{item.reason_text}</p>
                {item.task_id !== null && item.on_critical_path && (
                  <p className="text-xs font-medium text-amber-900">
                    On the critical path: this delay moves the finish date.
                    {item.blocked_downstream_count > 0 &&
                      ` It also blocks ${item.blocked_downstream_count} later ${
                        item.blocked_downstream_count === 1 ? "task" : "tasks"
                      }.`}
                  </p>
                )}
                {item.task_id !== null &&
                  !item.on_critical_path &&
                  item.slack_days !== null &&
                  item.slack_days !== undefined && (
                    <p className="text-xs text-slate-700">
                      Has {item.slack_days} {item.slack_days === 1 ? "day" : "days"} of slack: the
                      finish date is not affected yet.
                    </p>
                  )}
                <p className="text-xs text-slate-600">
                  Responsible office: <strong>{item.responsible_office_name}</strong> · Escalation:{" "}
                  <strong>L{item.escalation_level} ({item.escalation_label})</strong>
                </p>
                <p className="text-xs text-blue-800">
                  Suggested next step: {item.suggested_next_step}
                </p>
              </div>
              {canDecide && activeFlagId !== item.flag_id && (
                <button
                  onClick={() => {
                    setNotice(null);
                    setActiveFlagId(item.flag_id);
                  }}
                  className="bg-slate-900 text-white text-xs font-medium px-3 py-1.5 rounded hover:bg-slate-800"
                >
                  Record Decision
                </button>
              )}
            </div>

            {canDecide && activeFlagId === item.flag_id && (
              <DecisionForm
                item={item}
                officers={officers ?? []}
                onCancel={() => setActiveFlagId(null)}
                onSaved={async (workState) => {
                  setActiveFlagId(null);
                  setNotice(
                    workState === "proposed"
                      ? `Decision recorded. ${item.work_code} moved back to 'proposed' for re-approval.`
                      : "Decision recorded and tracked below."
                  );
                  await refresh();
                }}
              />
            )}
          </article>
        ))}
      </section>

      <section className="bg-white border border-slate-200 rounded-md">
        <div className="p-4 border-b border-slate-200">
          <h2 className="text-base font-semibold text-slate-900">
            Tracked Review Actions ({actions?.length ?? 0})
          </h2>
        </div>
        <div className="divide-y divide-slate-200 text-sm">
          {(actions?.length ?? 0) === 0 && (
            <p className="p-4 text-slate-500">No review actions recorded yet.</p>
          )}
          {(actions ?? []).map((act) => (
            <div key={act.id} className="p-4 flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Link
                    to={`/officer/works/${act.work_id}`}
                    className="font-mono text-blue-700 hover:underline"
                  >
                    {act.work_code}
                  </Link>
                  <StatusBadge value={act.status} />
                  {act.work_state === "proposed" && (
                    <span className="text-amber-800 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded">
                      Awaiting re-approval
                    </span>
                  )}
                </div>
                <div className="font-medium text-slate-900">{act.decision_text}</div>
                <div className="text-xs text-slate-600">
                  {act.assignee_name ? `Assignee: ${act.assignee_name} · ` : ""}
                  {act.new_deadline ? `New deadline: ${act.new_deadline} · ` : ""}
                  Evidence: {act.evidence_count} attached
                  {act.evidence_required ? " (required to close)" : " (optional)"}
                </div>
              </div>
              {canDecide && act.status === "open" && (
                <button
                  onClick={async () => {
                    setActionError(null);
                    try {
                      await closeReviewAction(act.id);
                      await refresh();
                    } catch (err) {
                      setActionError(err instanceof Error ? err.message : "Unable to close action.");
                    }
                  }}
                  className="text-xs border border-slate-300 px-3 py-1.5 rounded hover:bg-slate-50"
                >
                  Close Action
                </button>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
