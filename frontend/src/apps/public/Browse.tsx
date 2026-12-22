import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchPublicWorks } from "../../lib/api";

const BLOCKS = ["Beldaur", "Alauli", "Chautham"];
const DEPARTMENTS = [
  "Building Construction",
  "Public Health Engineering",
  "District Education Office",
  "Block Development Office",
  "Municipal or Panchayat Body",
];
const STAGES = ["Approved", "In Progress", "Completed", "Under Review", "Closed"];

export default function PublicBrowse() {
  const [block, setBlock] = useState("");
  const [department, setDepartment] = useState("");
  const [stage, setStage] = useState("");

  const { data: works, isLoading, error } = useQuery({
    queryKey: ["public-works", block, department, stage],
    queryFn: () =>
      fetchPublicWorks({
        block: block || undefined,
        department: department || undefined,
        stage: stage || undefined,
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Citizen Public Portal
        </div>
        <h1 className="text-2xl font-semibold text-slate-900">Published District Works</h1>
        <p className="text-sm text-slate-600">
          Publicly cleared status records for Khagaria district works. No login required.
        </p>
      </div>

      <div className="bg-white border border-slate-200 rounded-md p-4 flex flex-wrap gap-3">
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
          value={department}
          onChange={(e) => setDepartment(e.target.value)}
          className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
        >
          <option value="">All departments</option>
          {DEPARTMENTS.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <select
          aria-label="Filter by stage"
          value={stage}
          onChange={(e) => setStage(e.target.value)}
          className="border border-slate-300 rounded px-2.5 py-1.5 text-sm bg-white"
        >
          <option value="">All stages</option>
          {STAGES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {isLoading && <p className="text-sm text-slate-500">Loading published works...</p>}
      {error && (
        <div className="p-4 rounded bg-red-50 border border-red-200 text-sm text-red-700">
          {error instanceof Error ? error.message : "Unable to load published works."}
        </div>
      )}
      {!isLoading && (works?.length ?? 0) === 0 && (
        <div className="bg-white border border-slate-200 rounded-md p-6 text-sm text-slate-500 text-center">
          No published works match the selected filters.
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {(works ?? []).map((work) => (
          <Link
            key={work.code}
            to={`/public/works/${work.code}`}
            className="block bg-white border border-slate-200 rounded-md p-4 hover:border-slate-400 transition-colors space-y-2"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-xs text-slate-500">{work.code}</span>
              <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-blue-50 text-blue-800 border border-blue-200">
                {work.stage}
              </span>
            </div>
            <h2 className="font-semibold text-slate-900 leading-snug">{work.title}</h2>
            <div className="text-xs text-slate-600">
              Block: <strong>{work.block}</strong>
              {work.deadline ? ` · Target: ${work.deadline}` : ""}
            </div>
            <div className="text-xs text-slate-500">
              Offices: {work.responsible_office_names.join(", ") || "—"}
            </div>
            {work.approved_delay_reason && (
              <div className="text-xs bg-amber-50 border border-amber-200 text-amber-900 rounded px-2 py-1">
                Delay note: {work.approved_delay_reason}
              </div>
            )}
          </Link>
        ))}
      </div>
    </div>
  );
}
