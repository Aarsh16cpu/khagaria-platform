import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createWork, proposeWork } from "../../lib/api";
import { useAuth } from "../../lib/auth";

const CATEGORIES = [
  { value: "school_repair", label: "School Repair" },
  { value: "drainage_clearance", label: "Drainage Clearance" },
  { value: "flood_relief_request", label: "Flood Relief Request" },
];

const BLOCKS = ["Beldaur", "Alauli", "Chautham"];

function defaultTargetDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 20);
  return d.toISOString().slice(0, 10);
}

export default function LodgeWork() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("school_repair");
  const [block, setBlock] = useState("Beldaur");
  const [priority, setPriority] = useState(1);
  const [targetDate, setTargetDate] = useState(defaultTargetDate());
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!user || user.role !== "authority") {
    return (
      <section className="bg-white border border-slate-200 rounded-md p-6">
        <h1 className="text-xl font-semibold mb-2">Lodge a Work</h1>
        <p className="text-sm text-slate-600">
          Switch to an <strong>Authority</strong> role (District Magistrate) in the top bar to lodge
          a new work.
        </p>
      </section>
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const work = await createWork({
        title,
        category,
        block,
        priority,
        target_date: targetDate,
        latitude: latitude ? Number(latitude) : null,
        longitude: longitude ? Number(longitude) : null,
      });
      try {
        await proposeWork(work.id);
      } catch {
        // If no template matches, open the draft work directly.
      }
      navigate(`/officer/works/${work.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to lodge work.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="max-w-2xl bg-white border border-slate-200 rounded-md p-6">
      <h1 className="text-xl font-semibold text-slate-900 mb-1">Lodge a Work</h1>
      <p className="text-sm text-slate-600 mb-5">
        Creates a single permanent district work ID, generates a proposed cross-department task
        graph from the matching template, and ranks eligible officers with plain-language reasons
        for your approval.
      </p>

      {error && (
        <div className="mb-4 p-3 rounded border border-red-200 bg-red-50 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-title">
            Work Title
          </label>
          <input
            id="work-title"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Repair Government Middle School, Beldaur"
            className="w-full border border-slate-300 rounded px-3 py-2 text-sm"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-category">
              Category
            </label>
            <select
              id="work-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm bg-white"
            >
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>{c.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-block">
              Block
            </label>
            <select
              id="work-block"
              value={block}
              onChange={(e) => setBlock(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm bg-white"
            >
              {BLOCKS.map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-priority">
              Priority
            </label>
            <select
              id="work-priority"
              value={priority}
              onChange={(e) => setPriority(Number(e.target.value))}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm bg-white"
            >
              <option value={1}>1 — High (Urgent)</option>
              <option value={2}>2 — Medium</option>
              <option value={3}>3 — Normal</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-target">
              Target Completion Date
            </label>
            <input
              id="work-target"
              type="date"
              required
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-lat">
              Latitude (optional)
            </label>
            <input
              id="work-lat"
              type="number"
              step="any"
              value={latitude}
              onChange={(e) => setLatitude(e.target.value)}
              placeholder="25.556"
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1" htmlFor="work-lon">
              Longitude (optional)
            </label>
            <input
              id="work-lon"
              type="number"
              step="any"
              value={longitude}
              onChange={(e) => setLongitude(e.target.value)}
              placeholder="86.721"
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="pt-2">
          <button
            type="submit"
            disabled={submitting}
            className="bg-slate-900 text-white text-sm font-medium px-5 py-2 rounded hover:bg-slate-800 disabled:opacity-60"
          >
            {submitting ? "Lodging & proposing..." : "Lodge Work & Propose Plan"}
          </button>
        </div>
      </form>
    </section>
  );
}
