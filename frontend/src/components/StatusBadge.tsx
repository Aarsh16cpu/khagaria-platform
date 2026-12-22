import { statusLabel } from "../lib/labels";

const BADGE_STYLES: Record<string, string> = {
  draft: "bg-slate-100 text-slate-700 border-slate-300",
  proposed: "bg-amber-50 text-amber-800 border-amber-300",
  approved: "bg-blue-50 text-blue-800 border-blue-300",
  in_progress: "bg-indigo-50 text-indigo-800 border-indigo-300",
  completed: "bg-emerald-50 text-emerald-800 border-emerald-300",
  closed: "bg-slate-200 text-slate-800 border-slate-400",
  not_started: "bg-slate-100 text-slate-600 border-slate-300",
  blocked: "bg-red-50 text-red-800 border-red-300",
  done: "bg-emerald-50 text-emerald-800 border-emerald-300",
  open: "bg-amber-50 text-amber-800 border-amber-300",
};

export function StatusBadge({ value }: { value: string }) {
  const classes = BADGE_STYLES[value] ?? "bg-slate-100 text-slate-700 border-slate-300";
  return (
    <span
      className={`inline-block text-[11px] font-medium px-2 py-0.5 rounded border whitespace-nowrap ${classes}`}
    >
      {statusLabel(value)}
    </span>
  );
}
