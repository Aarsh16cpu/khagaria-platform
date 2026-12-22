import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchDepartments, fetchFlags, fetchWorks, fetchWorksSummary } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { StatusBadge } from "../../components/StatusBadge";
import { statusLabel } from "../../lib/labels";

const BLOCKS = ["Beldaur", "Alauli", "Chautham"];
const STATES = ["draft", "proposed", "approved", "in_progress", "completed", "closed"];

export default function OfficerDashboard() {
  const { user } = useAuth();
  const [block, setBlock] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [state, setState] = useState("");

  const { data: summary } = useQuery({
    queryKey: ["works-summary", user?.id],
    queryFn: fetchWorksSummary,
    enabled: Boolean(user),
  });

  const { data: departments } = useQuery({
    queryKey: ["departments", user?.id],
    queryFn: fetchDepartments,
    enabled: Boolean(user),
  });

  const { data: flags } = useQuery({
    queryKey: ["flags", user?.id],
    queryFn: () => fetchFlags(),
    enabled: Boolean(user),
  });

  const { data: works, isLoading, error } = useQuery({
    queryKey: ["works", user?.id, block, departmentId, state],
    queryFn: () =>
      fetchWorks({
        block: block || undefined,
        department_id: departmentId ? Number(departmentId) : undefined,
        state: state || undefined,
      }),
    enabled: Boolean(user),
  });

  if (!user) {
    return (
      <section className="bg-white border border-slate-200 rounded-md p-6">
        <h1 className="text-xl font-semibold mb-2">Officer Dashboard</h1>
        <p className="text-sm text-slate-600">
          Select an officer using the <strong>Act as</strong> role switcher in the top bar to view
          internal district works. Citizens can browse published records in the{" "}
          <Link to="/public" className="text-blue-700 underline">
            Public Portal
          </Link>
          .
        </p>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Officer Dashboard</h1>
          <p className="text-sm text-slate-600">
            Signed in as {user.name} ({user.designation})
          </p>
        </div>
        {user.role === "authority" && (
          <Link
            to="/officer/works/new"
            className="bg-slate-900 text-white text-sm font-medium px-4 py-2 rounded hover:bg-slate-800"
          >
            Lodge a Work
          </Link>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        <div className="bg-white border border-slate-200 rounded p-3">
          <div className="text-xs text-slate-500 uppercase">Total</div>
          <div className="text-2xl font-semibold">{summary?.total ?? 0}</div>
        </div>
        <div className="bg-red-50 border border-red-200 rounded p-3">
          <div className="text-xs text-red-700 uppercase">Open Flags</div>
          <div className="text-2xl font-semibold text-red-800">{flags?.length ?? 0}</div>
        </div>
        {STATES.map((st) => (
          <div key={st} className="bg-white border border-slate-200 rounded p-3">
            <div className="text-xs text-slate-500 uppercase">{statusLabel(st)}</div>
            <div className="text-2xl font-semibold">{summary?.by_state?.[st] ?? 0}</div>
          </div>
        ))}
      </div>

      <section className="bg-white border border-slate-200 rounded-md">
        <div className="p-4 border-b border-slate-200 flex flex-wrap gap-3 items-center">
          <select
            aria-label="Filter by block"
            value={block}
            onChange={(e) => setBlock(e.target.value)}
            className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
          >
            <option value="">All blocks</option>
            {BLOCKS.map((b) => (
              <option key={b} value={b}>{b}</option>
            ))}
          </select>
          <select
            aria-label="Filter by department"
            value={departmentId}
            onChange={(e) => setDepartmentId(e.target.value)}
            className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
          >
            <option value="">All departments</option>
            {(departments ?? []).map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <select
            aria-label="Filter by state"
            value={state}
            onChange={(e) => setState(e.target.value)}
            className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
          >
            <option value="">All states</option>
            {STATES.map((st) => (
              <option key={st} value={st}>{statusLabel(st)}</option>
            ))}
          </select>
        </div>

        {error && (
          <div className="p-4 text-sm text-red-700 bg-red-50 border-b border-red-200">
            {error instanceof Error ? error.message : "Failed to load works."}
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Work Code</th>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Block</th>
                <th className="px-4 py-3">Departments</th>
                <th className="px-4 py-3">Tasks</th>
                <th className="px-4 py-3">Target</th>
                <th className="px-4 py-3">Projected Finish</th>
                <th className="px-4 py-3">State</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {isLoading && (
                <tr>
                  <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                    Loading works...
                  </td>
                </tr>
              )}
              {!isLoading && (works?.length ?? 0) === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                    No works match the current filters.
                  </td>
                </tr>
              )}
              {(works ?? []).map((work) => (
                <tr key={work.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono text-xs whitespace-nowrap">
                    <Link to={`/officer/works/${work.id}`} className="text-blue-700 hover:underline">
                      {work.code}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    <Link to={`/officer/works/${work.id}`} className="hover:underline">
                      {work.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3">{work.block}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {work.department_names.join(", ") || "—"}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {work.done_count}/{work.task_count}
                    {work.blocked_count > 0 && (
                      <span className="ml-1.5 text-xs text-red-700 font-medium">
                        ({work.blocked_count} blocked)
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-xs">{work.target_date}</td>
                  <td className="px-4 py-3 whitespace-nowrap text-xs">
                    {work.projected_finish_date ?? "—"}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={work.state} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
