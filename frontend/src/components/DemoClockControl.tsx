import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchClockStatus, updateDemoClock } from "../lib/api";
import { useAuth } from "../lib/auth";

function addDays(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y, (m ?? 1) - 1, d ?? 1));
  dt.setUTCDate(dt.getUTCDate() + days);
  return dt.toISOString().slice(0, 10);
}

export function DemoClockControl() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [dateInput, setDateInput] = useState("");
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const { data: clock } = useQuery({
    queryKey: ["demo-clock"],
    queryFn: fetchClockStatus,
  });

  if (!clock) return null;
  const isCoordinator = user?.role === "coordinator";

  async function applyDate(nextDate: string) {
    if (!nextDate) return;
    setBusy(true);
    try {
      await updateDemoClock({ date: nextDate });
      setDateInput(nextDate);
      await queryClient.invalidateQueries();
      setOpen(false);
    } finally {
      setBusy(false);
    }
  }

  async function resetClock() {
    setBusy(true);
    try {
      await updateDemoClock({ clear: true });
      setDateInput("");
      await queryClient.invalidateQueries();
      setOpen(false);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => isCoordinator && setOpen((prev) => !prev)}
        className={`text-xs px-2.5 py-1 rounded border whitespace-nowrap ${
          clock.is_overridden
            ? "bg-amber-400 text-slate-950 border-amber-200 font-semibold"
            : "bg-slate-800 text-slate-200 border-slate-600"
        } ${isCoordinator ? "cursor-pointer hover:opacity-90" : "cursor-default"}`}
        title={isCoordinator ? "Click to adjust demo date" : "Current system/demo date"}
      >
        {clock.is_overridden ? `DEMO DATE: ${clock.today} (override)` : `Date: ${clock.today}`}
      </button>

      {isCoordinator && open && (
        <div className="absolute right-0 mt-2 w-64 bg-white text-slate-900 border border-slate-200 rounded-md shadow-lg p-3 z-50 space-y-2.5">
          <div className="text-xs font-semibold">Demo Date Control (Coordinator)</div>
          <input
            type="date"
            aria-label="Override demo date"
            value={dateInput || clock.today}
            onChange={(e) => setDateInput(e.target.value)}
            className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => void applyDate(dateInput || clock.today)}
            className="w-full bg-slate-900 text-white text-xs px-2 py-1.5 rounded hover:bg-slate-800 disabled:opacity-60"
          >
            Set Date
          </button>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void applyDate(addDays(clock.today, 7))}
              className="flex-1 bg-amber-100 text-amber-950 border border-amber-300 text-xs px-2 py-1.5 rounded hover:bg-amber-200 disabled:opacity-60"
            >
              +7 days
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void resetClock()}
              className="flex-1 border border-slate-300 text-xs px-2 py-1.5 rounded hover:bg-slate-50 disabled:opacity-60"
            >
              Reset to today
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
