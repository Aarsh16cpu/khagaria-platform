import { FormEvent, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchPublicWork, submitCitizenFeedback } from "../../lib/api";
import { reportStatusLabel } from "../../lib/labels";

const TIMELINE = ["Under Review", "Approved", "In Progress", "Completed"];

export default function PublicWorkPage() {
  const { code } = useParams();
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");
  const [submittedRef, setSubmittedRef] = useState<string | null>(null);
  const [fbError, setFbError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const { data: work, isLoading, error } = useQuery({
    queryKey: ["public-work", code],
    queryFn: () => fetchPublicWork(code!),
    enabled: Boolean(code),
  });

  if (isLoading) return <p className="text-sm text-slate-500">Loading published record...</p>;
  if (error || !work) {
    return (
      <div className="bg-white border border-slate-200 rounded-md p-6 space-y-2">
        <h1 className="text-lg font-semibold">Work not published</h1>
        <p className="text-sm text-slate-600">
          {error instanceof Error ? error.message : "No public snapshot found for this work code."}
        </p>
        <Link to="/public" className="text-sm text-blue-700 underline">
          ← Back to public works
        </Link>
      </div>
    );
  }

  const currentIdx = TIMELINE.indexOf(work.stage);

  async function handleFeedback(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFbError(null);
    setSubmittedRef(null);
    try {
      const res = await submitCitizenFeedback(work!.code, {
        message,
        contact: contact.trim() || undefined,
      });
      setSubmittedRef(`Report #${res.id} submitted (${reportStatusLabel(res.status)}).`);
      setMessage("");
      setContact("");
    } catch (err) {
      setFbError(err instanceof Error ? err.message : "Could not submit feedback.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Link to="/public" className="text-blue-700 hover:underline">
            ← All Published Works
          </Link>
          <span className="font-mono text-slate-500">{work.code}</span>
          <span className="font-medium px-2 py-0.5 rounded bg-blue-50 text-blue-800 border border-blue-200">
            {work.stage}
          </span>
        </div>
        <h1 className="text-2xl font-semibold text-slate-900">{work.title}</h1>
        <div className="flex flex-wrap gap-4 text-sm text-slate-600">
          <span>Block: <strong>{work.block}</strong></span>
          <span>Target Date: <strong>{work.deadline ?? "TBD"}</strong></span>
          <span>Last Updated: <strong>{new Date(work.published_at).toLocaleDateString()}</strong></span>
        </div>
        <div className="text-xs text-slate-600">
          Responsible offices: <strong>{work.responsible_office_names.join(", ") || "—"}</strong>
        </div>

        <div className="pt-3 grid grid-cols-4 gap-2" aria-label="Stage timeline">
          {TIMELINE.map((step, idx) => {
            const reached = currentIdx >= idx;
            return (
              <div
                key={step}
                className={`text-center text-xs py-1.5 px-2 rounded border ${
                  reached
                    ? "bg-slate-900 text-white border-slate-900 font-medium"
                    : "bg-slate-50 text-slate-400 border-slate-200"
                }`}
              >
                {step}
              </div>
            );
          })}
        </div>
      </div>

      {work.approved_delay_reason && (
        <section className="bg-amber-50 border border-amber-300 rounded-md p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-amber-900 mb-1">
            Approved Delay Reason
          </div>
          <p className="text-sm text-amber-950">{work.approved_delay_reason}</p>
        </section>
      )}

      <section className="bg-white border border-slate-200 rounded-md">
        <div className="p-4 border-b border-slate-200">
          <h2 className="text-base font-semibold text-slate-900">Work Components</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Component</th>
                <th className="px-4 py-2.5">Responsible Office</th>
                <th className="px-4 py-2.5">Deadline</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Public Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {work.tasks_public.map((task, idx) => (
                <tr key={`${task.title}-${idx}`}>
                  <td className="px-4 py-3 font-medium text-slate-900">{task.title}</td>
                  <td className="px-4 py-3 text-xs text-slate-700">{task.office}</td>
                  <td className="px-4 py-3 text-xs whitespace-nowrap">{task.deadline ?? "TBD"}</td>
                  <td className="px-4 py-3 text-xs font-medium">{task.public_status}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{task.summary ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Submit Citizen Feedback</h2>
          <p className="text-xs text-slate-600">
            Reports are recorded as unverified citizen feedback for district verification. Optional
            contact details are kept strictly internal and are never displayed publicly.
          </p>
        </div>

        {submittedRef && (
          <div className="p-3 rounded bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">
            {submittedRef}
          </div>
        )}
        {fbError && (
          <div className="p-3 rounded bg-red-50 border border-red-200 text-sm text-red-700">
            {fbError}
          </div>
        )}

        <form onSubmit={handleFeedback} className="space-y-3">
          <textarea
            required
            minLength={5}
            rows={3}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Share an observation or issue about this work..."
            className="w-full border border-slate-300 rounded px-3 py-2 text-sm"
          />
          <input
            type="text"
            value={contact}
            onChange={(e) => setContact(e.target.value)}
            placeholder="Phone or email (optional, kept private for follow-up)"
            className="w-full border border-slate-300 rounded px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={busy}
            className="bg-slate-900 text-white text-sm font-medium px-4 py-2 rounded hover:bg-slate-800 disabled:opacity-60"
          >
            {busy ? "Submitting..." : "Submit Feedback"}
          </button>
        </form>
      </section>
    </div>
  );
}
