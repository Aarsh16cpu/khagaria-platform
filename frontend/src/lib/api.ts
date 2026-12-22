const TOKEN_KEY = "khagaria_demo_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browsing modes.
  }
}

export interface ApiErrorBody {
  code?: string;
  detail?: string;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, detail: string) {
    super(detail);
    this.status = status;
    this.code = code;
  }
}

export interface FeaturesResponse {
  modules: string[];
  public: {
    show_officer_names: boolean;
  };
}

export interface DemoOfficer {
  id: number;
  name: string;
  designation: string;
  role: "authority" | "dept_head" | "field_staff" | "coordinator";
  office_name: string;
  department_name: string | null;
}

export interface CurrentUser {
  id: number;
  name: string;
  designation: string;
  office_id: number;
  office_name: string;
  department_id: number | null;
  department_name: string | null;
  role: "authority" | "dept_head" | "field_staff" | "coordinator";
}

export interface DemoLoginResponse {
  access_token: string;
  token_type: string;
  expires_at: number;
  user: CurrentUser;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = {};
  if (!isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(path, {
    ...init,
    headers: {
      ...headers,
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    throw new ApiError(
      response.status,
      body.code || `HTTP_${response.status}`,
      body.detail || response.statusText || `Request failed (${response.status})`
    );
  }
  return response.json() as Promise<T>;
}

export function fetchFeatures(): Promise<FeaturesResponse> {
  return apiFetch<FeaturesResponse>("/api/v1/features");
}

export function fetchDemoOfficers(): Promise<DemoOfficer[]> {
  return apiFetch<DemoOfficer[]>("/api/v1/auth/demo-officers");
}

export function demoLogin(officerId: number): Promise<DemoLoginResponse> {
  return apiFetch<DemoLoginResponse>("/api/v1/auth/demo-login", {
    method: "POST",
    body: JSON.stringify({ officer_id: officerId }),
  });
}

export function fetchMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>("/api/v1/auth/me");
}

export interface Department {
  id: number;
  name: string;
  code: string;
}

export interface Officer {
  id: number;
  name: string;
  designation: string;
  office_id: number;
  office_name: string;
  department_id: number | null;
  department_name: string | null;
  role: string;
  is_active: boolean;
  on_leave: boolean;
}

export interface WorkSummary {
  id: number;
  code: string;
  title: string;
  category: string;
  block: string;
  latitude: number | null;
  longitude: number | null;
  priority: number;
  target_date: string;
  state: string;
  approved_delay_reason: string | null;
  created_by: number;
  created_at: string;
  task_count: number;
  done_count: number;
  blocked_count: number;
  department_names: string[];
  projected_finish_date: string | null;
}

export interface TaskItem {
  id: number;
  work_id: number;
  department_id: number;
  department_name: string;
  owner_id: number | null;
  owner_name: string | null;
  owner_designation: string | null;
  owner_office_id: number | null;
  owner_office_name: string | null;
  title: string;
  planned_days: number;
  start_date: string | null;
  deadline: string | null;
  status: string;
  blocker_reason: string | null;
  public_summary: string | null;
  completed_at: string | null;
  sort_order: number;
  depends_on_task_ids: number[];
  is_critical: boolean;
  slack_days: number;
  earliest_start: string | null;
  earliest_finish: string | null;
}

export interface WorkDetail {
  id: number;
  code: string;
  title: string;
  category: string;
  block: string;
  latitude: number | null;
  longitude: number | null;
  priority: number;
  target_date: string;
  state: string;
  approved_delay_reason: string | null;
  created_by: number;
  created_at: string;
  tasks: TaskItem[];
  dependencies: [number, number][];
  critical_task_ids: number[];
  projected_finish_date: string | null;
  schedule_slip_days: number;
}

export interface WorkStateCounts {
  total: number;
  by_state: Record<string, number>;
}

export interface AuditEventItem {
  id: number;
  actor_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string;
  before_json: Record<string, unknown> | null;
  after_json: Record<string, unknown> | null;
  reason: string | null;
  created_at: string;
}

export function fetchDepartments(): Promise<Department[]> {
  return apiFetch<Department[]>("/api/v1/org/departments");
}

export function fetchOfficers(): Promise<Officer[]> {
  return apiFetch<Officer[]>("/api/v1/org/officers");
}

export function fetchWorksSummary(): Promise<WorkStateCounts> {
  return apiFetch<WorkStateCounts>("/api/v1/works/summary");
}

export function fetchWorks(filters?: {
  block?: string;
  department_id?: number;
  state?: string;
}): Promise<WorkSummary[]> {
  const params = new URLSearchParams();
  if (filters?.block) params.set("block", filters.block);
  if (filters?.department_id) params.set("department_id", String(filters.department_id));
  if (filters?.state) params.set("state", filters.state);
  const qs = params.toString();
  return apiFetch<WorkSummary[]>(`/api/v1/works${qs ? `?${qs}` : ""}`);
}

export function fetchWorkDetail(workId: number): Promise<WorkDetail> {
  return apiFetch<WorkDetail>(`/api/v1/works/${workId}`);
}

export function createWork(payload: {
  title: string;
  category: string;
  block: string;
  priority: number;
  target_date: string;
  latitude?: number | null;
  longitude?: number | null;
}): Promise<WorkDetail> {
  return apiFetch<WorkDetail>("/api/v1/works", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function addTask(
  workId: number,
  payload: {
    title: string;
    department_id: number;
    owner_id?: number | null;
    planned_days: number;
    deadline?: string | null;
    public_summary?: string | null;
    depends_on_task_ids: number[];
  }
): Promise<WorkDetail> {
  return apiFetch<WorkDetail>(`/api/v1/works/${workId}/tasks`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function patchTask(
  taskId: number,
  payload: {
    title?: string;
    owner_id?: number | null;
    planned_days?: number;
    deadline?: string | null;
    public_summary?: string | null;
    depends_on_task_ids?: number[];
  }
): Promise<TaskItem> {
  return apiFetch<TaskItem>(`/api/v1/tasks/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteTask(taskId: number): Promise<void> {
  return fetch(`/api/v1/tasks/${taskId}`, {
    method: "DELETE",
    headers: getStoredToken() ? { Authorization: `Bearer ${getStoredToken()}` } : {},
  }).then(async (res) => {
    if (!res.ok) {
      const body = (await res.json().catch(() => ({}))) as ApiErrorBody;
      throw new ApiError(res.status, body.code || `HTTP_${res.status}`, body.detail || res.statusText);
    }
  });
}

export function approveWork(workId: number): Promise<WorkDetail> {
  return apiFetch<WorkDetail>(`/api/v1/works/${workId}/approve`, {
    method: "POST",
  });
}

export function fetchAudit(entity?: string): Promise<AuditEventItem[]> {
  const qs = entity ? `?entity=${encodeURIComponent(entity)}` : "";
  return apiFetch<AuditEventItem[]>(`/api/v1/audit${qs}`);
}

export interface CandidateSuggestion {
  officer_id: number;
  name: string;
  designation: string;
  office_name: string;
  role: string;
  explanation: string[];
}

export interface ProposedTask {
  task_id: number;
  title: string;
  department_id: number;
  department_name: string;
  owner_id: number | null;
  planned_days: number;
  start_date: string | null;
  deadline: string | null;
  depends_on_task_ids: number[];
  is_critical: boolean;
  candidates: CandidateSuggestion[];
}

export interface ProposalResponse {
  work_id: number;
  work_code: string;
  work_title: string;
  category: string;
  block: string;
  state: string;
  target_date: string;
  schedule_warning: {
    shortfall_days: number;
    message: string;
  } | null;
  tasks: ProposedTask[];
}

export function proposeWork(workId: number): Promise<ProposalResponse> {
  return apiFetch<ProposalResponse>(`/api/v1/works/${workId}/propose`, {
    method: "POST",
  });
}

export function fetchProposal(workId: number): Promise<ProposalResponse> {
  return apiFetch<ProposalResponse>(`/api/v1/works/${workId}/proposal`);
}

export interface MyTaskItem {
  id: number;
  work_id: number;
  work_code: string;
  work_title: string;
  work_block: string;
  work_priority: number;
  department_id: number;
  department_name: string;
  title: string;
  planned_days: number;
  start_date: string | null;
  deadline: string | null;
  status: string;
  blocker_reason: string | null;
  public_summary: string | null;
  completed_at: string | null;
}

export interface EvidenceItem {
  id: number;
  task_id: number;
  kind: string;
  original_filename: string;
  mime_type: string;
  uploaded_by: number;
  uploaded_by_name: string;
  captured_at: string;
  latitude: number | null;
  longitude: number | null;
}

export interface FlagItem {
  id: number;
  task_id: number | null;
  task_title: string | null;
  work_id: number;
  work_code: string;
  work_title: string;
  reason_code: string;
  reason_text: string;
  responsible_office_id: number;
  responsible_office_name: string;
  raised_at: string;
  resolved_at: string | null;
  escalation_level: number;
  escalation_label: string;
}

export interface FileReferenceItem {
  id: number;
  work_id: number;
  task_id: number | null;
  efile_number: string;
  pending_since: string;
  decision_required: string;
  resolved_at: string | null;
}

export interface ClockStatus {
  is_overridden: boolean;
  now: string;
  today: string;
}

export function fetchMyTasks(): Promise<MyTaskItem[]> {
  return apiFetch<MyTaskItem[]>("/api/v1/officers/me/tasks");
}

export function updateTaskStatus(
  taskId: number,
  payload: { status: string; blocker_reason?: string | null }
): Promise<{ id: number; status: string; blocker_reason: string | null; work_state: string | null }> {
  return apiFetch(`/api/v1/tasks/${taskId}/status`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function uploadTaskEvidence(
  taskId: number,
  file: File,
  kind: "photo" | "document" = "photo"
): Promise<EvidenceItem> {
  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file);
  return apiFetch<EvidenceItem>(`/api/v1/tasks/${taskId}/evidence`, {
    method: "POST",
    body: form,
  });
}

export function fetchTaskEvidence(taskId: number): Promise<EvidenceItem[]> {
  return apiFetch<EvidenceItem[]>(`/api/v1/tasks/${taskId}/evidence`);
}

export function fetchFlags(workId?: number): Promise<FlagItem[]> {
  const qs = workId ? `?work_id=${workId}&open_only=true` : "?open_only=true";
  return apiFetch<FlagItem[]>(`/api/v1/flags${qs}`);
}

export function fetchFileReferences(workId: number): Promise<FileReferenceItem[]> {
  return apiFetch<FileReferenceItem[]>(`/api/v1/works/${workId}/file-references`);
}

export function createFileReference(
  workId: number,
  payload: { task_id?: number | null; efile_number: string; pending_since: string; decision_required: string }
): Promise<FileReferenceItem> {
  return apiFetch<FileReferenceItem>(`/api/v1/works/${workId}/file-references`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function resolveFileReference(refId: number): Promise<FileReferenceItem> {
  return apiFetch<FileReferenceItem>(`/api/v1/file-references/${refId}/resolve`, {
    method: "POST",
  });
}

export function fetchClockStatus(): Promise<ClockStatus> {
  return apiFetch<ClockStatus>("/api/v1/admin/clock");
}

export function updateDemoClock(payload: { date?: string; clear?: boolean }): Promise<ClockStatus> {
  return apiFetch<ClockStatus>("/api/v1/admin/clock", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface ReviewItem {
  flag_id: number;
  work_id: number;
  work_code: string;
  work_title: string;
  work_block: string;
  work_priority: number;
  work_state: string;
  task_id: number | null;
  task_title: string | null;
  task_deadline: string | null;
  reason_code: string;
  reason_text: string;
  responsible_office_id: number;
  responsible_office_name: string;
  escalation_level: number;
  escalation_label: string;
  days_overdue: number;
  blocked_downstream_count: number;
  on_critical_path?: boolean;
  slack_days?: number | null;
  suggested_next_step: string;
  raised_at: string;
}

export interface ReviewActionItem {
  id: number;
  work_id: number;
  work_code: string;
  work_title: string;
  work_state: string;
  task_id: number | null;
  task_title: string | null;
  flag_id: number | null;
  decision_text: string;
  assignee_id: number | null;
  assignee_name: string | null;
  new_deadline: string | null;
  evidence_required: boolean;
  evidence_count: number;
  status: string;
  created_by: number;
  created_at: string;
  closed_at: string | null;
}

export function fetchReviewList(): Promise<ReviewItem[]> {
  return apiFetch<ReviewItem[]>("/api/v1/review/list");
}

export function fetchReviewActions(): Promise<ReviewActionItem[]> {
  return apiFetch<ReviewActionItem[]>("/api/v1/review/actions");
}

export function recordReviewDecision(payload: {
  work_id: number;
  task_id?: number | null;
  flag_id?: number | null;
  decision_text: string;
  assignee_id?: number | null;
  new_deadline?: string | null;
  evidence_required: boolean;
  approved_delay_reason?: string | null;
  revise_plan: boolean;
}): Promise<ReviewActionItem> {
  return apiFetch<ReviewActionItem>("/api/v1/review/decisions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function closeReviewAction(actionId: number): Promise<ReviewActionItem> {
  return apiFetch<ReviewActionItem>(`/api/v1/review/actions/${actionId}/close`, {
    method: "POST",
  });
}

export interface PublicTaskItem {
  title: string;
  office: string;
  department: string;
  deadline: string | null;
  public_status: string;
  summary: string | null;
}

export interface PublicWorkSnapshot {
  code: string;
  title: string;
  block: string;
  latitude: number | null;
  longitude: number | null;
  stage: string;
  department_names: string[];
  responsible_office_names: string[];
  tasks_public: PublicTaskItem[];
  deadline: string | null;
  approved_delay_reason: string | null;
  published_at: string;
}

export function publishWork(
  workId: number,
  approvedDelayReason?: string
): Promise<PublicWorkSnapshot> {
  return apiFetch<PublicWorkSnapshot>(`/api/v1/works/${workId}/publish`, {
    method: "POST",
    body: JSON.stringify({
      approved_delay_reason: approvedDelayReason?.trim() || null,
    }),
  });
}

export function fetchPublicWorks(filters?: {
  block?: string;
  department?: string;
  stage?: string;
}): Promise<PublicWorkSnapshot[]> {
  const params = new URLSearchParams();
  if (filters?.block) params.set("block", filters.block);
  if (filters?.department) params.set("department", filters.department);
  if (filters?.stage) params.set("stage", filters.stage);
  const qs = params.toString();
  return apiFetch<PublicWorkSnapshot[]>(`/api/v1/public/works${qs ? `?${qs}` : ""}`);
}

export function fetchPublicWork(code: string): Promise<PublicWorkSnapshot> {
  return apiFetch<PublicWorkSnapshot>(`/api/v1/public/works/${encodeURIComponent(code)}`);
}

export function submitCitizenFeedback(
  code: string,
  payload: { message: string; contact?: string }
): Promise<{ id: number; work_code: string; status: string; created_at: string }> {
  return apiFetch(`/api/v1/public/works/${encodeURIComponent(code)}/feedback`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface CitizenReportInternal {
  id: number;
  work_id: number;
  work_code: string;
  message: string;
  contact: string | null;
  status: string;
  created_at: string;
}

export function fetchCitizenReports(): Promise<CitizenReportInternal[]> {
  return apiFetch<CitizenReportInternal[]>("/api/v1/citizen-reports");
}

export function triageCitizenReport(
  reportId: number,
  status: "verified_finding" | "dismissed"
): Promise<CitizenReportInternal> {
  return apiFetch<CitizenReportInternal>(`/api/v1/citizen-reports/${reportId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}
