/**
 * Plain-language UI labels for internal API codes.
 * Raw machine codes remain unchanged in API requests and responses.
 */

export const ROLE_LABELS: Record<string, string> = {
  authority: "Authority",
  dept_head: "Dept Head",
  field_staff: "Field Staff",
  coordinator: "Coordinator",
};

export const STATUS_LABELS: Record<string, string> = {
  draft: "Draft",
  proposed: "Proposed",
  approved: "Approved",
  in_progress: "In progress",
  completed: "Completed",
  closed: "Closed",
  not_started: "Not started",
  blocked: "Blocked",
  done: "Done",
  open: "Open",
};

export const CATEGORY_LABELS: Record<string, string> = {
  school_repair: "School repair",
  drainage_clearance: "Drainage clearance",
  flood_relief_request: "Flood relief request",
};

export const FLAG_REASON_LABELS: Record<string, string> = {
  deadline_missed: "Deadline missed",
  blocker_raised: "Blocker raised",
  file_pending: "File pending decision",
  finding_unresolved: "Verified citizen finding",
};

export const REPORT_STATUS_LABELS: Record<string, string> = {
  unverified_citizen_report: "Unverified citizen report",
  verified_finding: "Verified finding",
  dismissed: "Dismissed",
};

export const AUDIT_ACTION_LABELS: Record<string, string> = {
  "auth.demo_login": "Officer sign-in (demo)",
  "work.created": "Work lodged",
  "work.proposed": "Proposal generated",
  "work.approved": "Plan approved",
  "work.completed": "Work completed",
  "work.published": "Published to public portal",
  "work.revised_by_review": "Work revised in review",
  "task.created": "Task added",
  "task.updated": "Task updated",
  "task.deleted": "Task removed",
  "task.status_changed": "Task status updated",
  "task.revised_by_review": "Task revised in review",
  "evidence.uploaded": "Evidence uploaded",
  "file_reference.created": "File reference linked",
  "file_reference.resolved": "File reference resolved",
  "flag.raised": "Flag raised",
  "flag.resolved": "Flag resolved",
  "flag.escalated": "Flag escalated",
  "review.decision_recorded": "Review decision recorded",
  "review.action_closed": "Review action closed",
  "citizen_report.triaged": "Citizen report reviewed",
  "clock.updated": "Demo date updated",
  "clock.cleared": "Demo date reset to today",
};

function fallbackHumanize(value: string): string {
  const cleaned = value.replace(/[_.]/g, " ").trim();
  return cleaned ? cleaned.charAt(0).toUpperCase() + cleaned.slice(1) : value;
}

export function roleLabel(role: string): string {
  return ROLE_LABELS[role] ?? fallbackHumanize(role);
}

export function statusLabel(value: string): string {
  return STATUS_LABELS[value] ?? fallbackHumanize(value);
}

export function categoryLabel(value: string): string {
  return CATEGORY_LABELS[value] ?? fallbackHumanize(value);
}

export function flagReasonLabel(code: string): string {
  return FLAG_REASON_LABELS[code] ?? fallbackHumanize(code);
}

export function reportStatusLabel(code: string): string {
  return REPORT_STATUS_LABELS[code] ?? fallbackHumanize(code);
}

export function auditActionLabel(action: string): string {
  return AUDIT_ACTION_LABELS[action] ?? fallbackHumanize(action);
}
