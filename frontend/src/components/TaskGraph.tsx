import { TaskItem } from "../lib/api";

interface TaskGraphProps {
  tasks: TaskItem[];
  dependencies: [number, number][];
}

const NODE_W = 220;
const NODE_H = 92;
const COL_GAP = 72;
const ROW_GAP = 26;
const PAD_X = 24;
const PAD_Y = 24;

export function TaskGraph({ tasks, dependencies }: TaskGraphProps) {
  if (tasks.length === 0) {
    return (
      <div className="border border-dashed border-slate-300 rounded p-6 text-sm text-slate-500 text-center">
        No tasks yet. Add tasks below or generate a proposal from a template (Phase 3).
      </div>
    );
  }

  // Compute topological layer for each task so arrows run cleanly left-to-right.
  const preds = new Map<number, number[]>();
  const taskMap = new Map<number, TaskItem>();
  for (const t of tasks) {
    taskMap.set(t.id, t);
    preds.set(t.id, []);
  }
  for (const [taskId, depId] of dependencies) {
    if (preds.has(taskId) && taskMap.has(depId)) {
      preds.get(taskId)!.push(depId);
    }
  }

  const layer = new Map<number, number>();
  const visiting = new Set<number>();
  function resolveLayer(id: number): number {
    if (layer.has(id)) return layer.get(id)!;
    if (visiting.has(id)) return 0;
    visiting.add(id);
    const p = preds.get(id) ?? [];
    const l = p.length === 0 ? 0 : Math.max(...p.map(resolveLayer)) + 1;
    visiting.delete(id);
    layer.set(id, l);
    return l;
  }

  for (const t of tasks) resolveLayer(t.id);

  const cols = new Map<number, TaskItem[]>();
  for (const t of tasks) {
    const l = layer.get(t.id) ?? 0;
    if (!cols.has(l)) cols.set(l, []);
    cols.get(l)!.push(t);
  }

  const maxCol = Math.max(...cols.keys());
  const maxRows = Math.max(...Array.from(cols.values()).map((arr) => arr.length));

  const pos = new Map<number, { x: number; y: number }>();
  for (let c = 0; c <= maxCol; c++) {
    const colTasks = cols.get(c) ?? [];
    colTasks.forEach((t, r) => {
      pos.set(t.id, {
        x: PAD_X + c * (NODE_W + COL_GAP),
        y: PAD_Y + r * (NODE_H + ROW_GAP),
      });
    });
  }

  const width = PAD_X * 2 + (maxCol + 1) * NODE_W + maxCol * COL_GAP;
  const height = PAD_Y * 2 + maxRows * NODE_H + Math.max(0, maxRows - 1) * ROW_GAP;

  return (
    <div className="overflow-x-auto border border-slate-200 rounded bg-slate-50">
      <svg width={width} height={height} className="block" role="img" aria-label="Task dependency graph">
        <defs>
          <marker id="arrow-normal" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0,0 L8,4 L0,8 Z" fill="#64748b" />
          </marker>
          <marker id="arrow-critical" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0,0 L8,4 L0,8 Z" fill="#b45309" />
          </marker>
        </defs>

        {dependencies.map(([taskId, depId]) => {
          const from = pos.get(depId);
          const to = pos.get(taskId);
          if (!from || !to) return null;
          const isCrit =
            taskMap.get(depId)?.is_critical && taskMap.get(taskId)?.is_critical;
          const x1 = from.x + NODE_W;
          const y1 = from.y + NODE_H / 2;
          const x2 = to.x;
          const y2 = to.y + NODE_H / 2;
          const midX = (x1 + x2) / 2;
          return (
            <path
              key={`${depId}-${taskId}`}
              d={`M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`}
              fill="none"
              stroke={isCrit ? "#b45309" : "#64748b"}
              strokeWidth={isCrit ? 2.5 : 1.5}
              markerEnd={isCrit ? "url(#arrow-critical)" : "url(#arrow-normal)"}
            />
          );
        })}

        {tasks.map((task) => {
          const p = pos.get(task.id);
          if (!p) return null;
          const border = task.status === "blocked"
            ? "#dc2626"
            : task.is_critical
            ? "#b45309"
            : "#cbd5e1";
          const fill = task.status === "done"
            ? "#ecfdf5"
            : task.status === "blocked"
            ? "#fef2f2"
            : "#ffffff";

          return (
            <g key={task.id} transform={`translate(${p.x}, ${p.y})`}>
              <rect
                width={NODE_W}
                height={NODE_H}
                rx={6}
                fill={fill}
                stroke={border}
                strokeWidth={task.is_critical || task.status === "blocked" ? 2 : 1}
              />
              <text x={10} y={20} fontSize={12} fontWeight={600} fill="#0f172a">
                {task.title.length > 26 ? `${task.title.slice(0, 25)}…` : task.title}
              </text>
              <text x={10} y={38} fontSize={10} fill="#475569">
                {task.department_name}
              </text>
              <text x={10} y={55} fontSize={10} fill="#334155">
                Owner: {task.owner_name ?? "Unassigned"}
              </text>
              <text x={10} y={73} fontSize={10} fill={task.is_critical ? "#92400e" : "#475569"}>
                {task.planned_days}d · Due {task.deadline ?? task.earliest_finish ?? "TBD"}
                {task.is_critical ? (
                  <tspan>
                    <title>
                      Critical path: delaying this task moves the work finish date.
                    </title>
                    {" · CRITICAL"}
                  </tspan>
                ) : (
                  <tspan>
                    <title>
                      {`This task can slip ${task.slack_days} ${task.slack_days === 1 ? "day" : "days"} without delaying the work.`}
                    </title>
                    {` · +${task.slack_days}d slack`}
                  </tspan>
                )}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
