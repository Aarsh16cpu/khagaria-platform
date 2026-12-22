import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchCitizenReports, triageCitizenReport } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { reportStatusLabel } from "../../lib/labels";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";

export default function CitizenReports() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const allowed = user && ["authority", "coordinator"].includes(user.role);

  const { data: reports, isLoading, error } = useQuery({
    queryKey: ["citizen-reports", user?.id],
    queryFn: fetchCitizenReports,
    enabled: Boolean(allowed),
  });

  if (!allowed) {
    return (
      <section className="bg-white border border-slate-200 rounded-md p-6">
        <h1 className="text-xl font-semibold mb-2">Citizen Reports</h1>
        <p className="text-sm text-slate-600">
          Switch to an <strong>Authority</strong> or <strong>Coordinator</strong> role to review
          and verify citizen feedback.
        </p>
      </section>
    );
  }

  async function handleTriage(id: number, nextStatus: "verified_finding" | "dismissed") {
    setBusyId(id);
    setActionError(null);
    setNotice(null);
    try {
      await triageCitizenReport(id, nextStatus);
      setNotice(
        nextStatus === "verified_finding"
          ? `Report #${id} marked as Verified finding and flagged for review.`
          : `Report #${id} dismissed.`
      );
      await queryClient.invalidateQueries({ queryKey: ["citizen-reports"] });
      await queryClient.invalidateQueries({ queryKey: ["flags"] });
      await queryClient.invalidateQueries({ queryKey: ["review-list"] });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to update citizen report.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Citizen Reports (Internal)</h1>
        <p className="text-sm text-slate-600">
          Contact details are shown internally for verification only and are never published on the
          public portal.
        </p>
      </div>

      {notice && (
        <div className="p-3 rounded border border-emerald-200 bg-emerald-50 text-sm text-emerald-800">
          {notice}
        </div>
      )}
      {actionError && <ErrorBanner message={actionError} onDismiss={() => setActionError(null)} />}
      {isLoading && <LoadingState message="Loading citizen reports..." />}
      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : "Unable to load citizen reports."}
        />
      )}

      {!isLoading && !error && (reports?.length ?? 0) === 0 && (
        <EmptyState
          title="No citizen reports submitted yet"
          description="Feedback sent from any published public work page will appear here for triage."
        />
      )}

      <div className="space-y-3">
        {(reports ?? []).map((report) => (
          <article
            key={report.id}
            className="bg-white border border-slate-200 rounded-md p-4 flex flex-wrap items-start justify-between gap-4"
          >
            <div className="space-y-1.5 flex-1 min-w-[240px]">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-semibold text-slate-700">Report #{report.id}</span>
                <Link
                  to={`/officer/works/${report.work_id}`}
                  className="font-mono text-blue-700 hover:underline"
                >
                  {report.work_code}
                </Link>
                <span className="px-2 py-0.5 rounded border border-slate-200 bg-slate-50 text-slate-800 font-medium">
                  {reportStatusLabel(report.status)}
                </span>
                <span className="text-slate-500">
                  {new Date(report.created_at).toLocaleString()}
                </span>
              </div>
              <p className="text-sm text-slate-900">{report.message}</p>
              <div className="text-xs text-slate-600">
                Private contact: <strong>{report.contact || "Not provided"}</strong>
              </div>
            </div>

            {report.status === "unverified_citizen_report" && (
              <div className="flex gap-2 shrink-0">
                <button
                  type="button"
                  disabled={busyId === report.id}
                  onClick={() => void handleTriage(report.id, "verified_finding")}
                  className="bg-slate-900 text-white text-xs font-medium px-3 py-1.5 rounded hover:bg-slate-800 disabled:opacity-60"
                >
                  Mark Verified Finding
                </button>
                <button
                  type="button"
                  disabled={busyId === report.id}
                  onClick={() => void handleTriage(report.id, "dismissed")}
                  className="border border-slate-300 text-xs font-medium px-3 py-1.5 rounded hover:bg-slate-50 disabled:opacity-60"
                >
                  Dismiss
                </button>
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
