import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchClockStatus, updateDemoClock } from "../lib/api";
import { useAuth } from "../lib/auth";

export function DemoClockControl() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [dateInput, setDateInput] = useState("");
  const [open, setOpen] = useState(false);

  const { data: clock } = useQuery({
    queryKey: ["demo-clock"],
    queryFn: fetchClockStatus,
  });

  if (!clock) return null;
  const isCoordinator = user?.role === "coordinator";

  async function applyDate() {
    if (!dateInput) return;
    await updateDemoClock({ date: dateInput });
    await queryClient.invalidateQueries();
    setOpen(false);
  }

  async function resetClock() {
    await updateDemoClock({ clear: true });
    await queryClient.invalidateQueries();
    setOpen(false);
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => isCoordinator && setOpen((prev) => !prev)}
        className={`text-[11px] px-2 py-1 rounded border whitespace-nowrap ${
          clock.is_overridden
            ? "bg-amber-500 text-slate-950 border-amber-300 font-semibold"
            : "bg-slate-800 text-slate-200 border-slate-600"
        } ${isCoordinator ? "cursor-pointer hover:opacity-90" : "cursor-default"}`}
        title={isCoordinator ? "Click to adjust demo clock" : "Current system/demo date"}
      >
        {clock.is_overridden ? `DEMO: ${clock.today}` : clock.today}
      </button>

      {isCoordinator && open && (
        <div className="absolute right-0 mt-2 w-60 bg-white text-slate-900 border border-slate-200 rounded-md shadow-lg p-3 z-50 space-y-2">
          <div className="text-xs font-semibold">Demo Clock (Coordinator)</div>
          <input
            type="date"
            aria-label="Override demo date"
            value={dateInput || clock.today}
            onChange={(e) => setDateInput(e.target.value)}
            className="w-full border border-slate-300 rounded px-2 py-1 text-xs"
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={applyDate}
              className="flex-1 bg-slate-900 text-white text-xs px-2 py-1 rounded hover:bg-slate-800"
            >
              Set Date
            </button>
            <button
              type="button"
              onClick={resetClock}
              className="flex-1 border border-slate-300 text-xs px-2 py-1 rounded hover:bg-slate-50"
            >
              Reset Live
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
