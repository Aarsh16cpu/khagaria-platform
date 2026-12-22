import { useAuth } from "../lib/auth";
import { roleLabel } from "../lib/labels";

export function RoleSwitcher() {
  const { user, officers, loading, error, switchOfficer } = useAuth();

  if (loading) {
    return <span className="text-xs text-slate-300">Loading roles...</span>;
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <label htmlFor="role-switcher" className="text-xs text-slate-300 whitespace-nowrap">
        Act as:
      </label>
      <select
        id="role-switcher"
        value={user?.id ?? ""}
        onChange={(e) => {
          const id = Number(e.target.value);
          if (id) void switchOfficer(id);
        }}
        className="bg-slate-800 text-white text-xs border border-slate-600 rounded px-2 py-1 max-w-[220px]"
      >
        <option value="">Public (unauthenticated)</option>
        {officers.map((officer) => (
          <option key={officer.id} value={officer.id}>
            {officer.name} — {roleLabel(officer.role)} ({officer.designation})
          </option>
        ))}
      </select>
      {user && (
        <span
          data-testid="current-user-badge"
          className="text-xs bg-slate-700 text-slate-100 px-2 py-0.5 rounded whitespace-nowrap"
        >
          {roleLabel(user.role)}: <strong>{user.name}</strong>
        </span>
      )}
      {error && <span className="text-xs text-amber-300">{error}</span>}
    </div>
  );
}
