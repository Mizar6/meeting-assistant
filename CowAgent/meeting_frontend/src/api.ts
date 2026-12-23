const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) || 'http://127.0.0.1:8770';

export interface MeetingSummary {
  id: string;
  title: string;
  date: string;
  participants: number;
  has_minutes: boolean;
}

export interface Participant {
  name: string;
  role: string;
  speaker: string;
}

export interface Segment {
  speaker: string;
  start: number | null;
  end: number | null;
  text: string;
}

export interface MeetingDetail {
  meeting: {
    id: string;
    title: string;
    date: string;
    source?: string;
    participants: Participant[];
    segments: Segment[];
  };
  minutes_markdown: string | null;
}

export interface Requirement {
  id: string;
  customer: string;
  summary: string;
  status: string;
  first_seen: string;
  last_seen: string;
  history: Array<{
    meeting_id: string;
    date: string;
    change: string;
    summary: string;
    evidence: string;
    start: string;
    end: string;
  }>;
}

export interface RequirementChange {
  requirement_id: string;
  customer: string;
  current_summary: string;
  status: string;
  meeting_id: string;
  date: string;
  change: string;
  summary: string;
  evidence: string;
  start: string;
  end: string;
}

export interface TaskItem {
  id: string;
  owner: string;
  task: string;
  due: string;
  assigned_by: string;
  status: string;
  evidence: string;
  start: string;
  end: string;
  meeting_id: string;
  meeting_title: string;
  date: string;
}

export interface DecisionItem {
  summary: string;
  evidence: string;
  start: string;
  end: string;
  meeting_id: string;
  meeting_title: string;
  date: string;
}

export interface StructuredData {
  status?: string;
  meeting_id?: string;
  transcript_truncated?: boolean;
  requirements?: Array<{
    id: string;
    customer: string;
    summary: string;
    change: string;
    evidence: string;
    start: string;
    end: string;
  }>;
  action_items?: Array<{
    id: string;
    owner: string;
    task: string;
    due: string;
    assigned_by: string;
    status: string;
    evidence: string;
    start: string;
    end: string;
  }>;
  decisions?: Array<{ summary: string; evidence: string; start: string; end: string }>;
}

export interface SpeakerStat {
  speaker: string;
  name: string;
  speaking_count: number;
  duration_seconds: number;
  duration: string;
  ratio: number;
}

export interface StatsData {
  available: boolean;
  reason?: string;
  total_speaking_seconds?: number;
  stats?: SpeakerStat[];
}

export interface CaptureStatus {
  running: boolean;
  pid: number | null;
  returncode: number | null;
  events: Array<Record<string, unknown>>;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  created_at?: string;
}

export interface ChatSessionSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatSessionDetail extends ChatSessionSummary {
  messages: ChatMessage[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  });
  const text = await response.text();
  let data: any = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { message: text };
  }
  if (!response.ok) {
    throw new Error(data?.message || `请求失败（${response.status}）`);
  }
  return data as T;
}

export async function getMeetings(): Promise<{ meetings: MeetingSummary[] }> {
  return request('/api/meetings');
}

export async function getMeeting(id: string): Promise<MeetingDetail> {
  return request(`/api/meetings/${encodeURIComponent(id)}`);
}

export async function getStructured(id: string): Promise<StructuredData> {
  return request(`/api/meetings/${encodeURIComponent(id)}/structured`);
}

export async function getStats(id: string): Promise<StatsData> {
  return request(`/api/meetings/${encodeURIComponent(id)}/stats`);
}

export async function getRequirements(): Promise<{ requirements: Requirement[] }> {
  return request('/api/requirements');
}

export async function getRequirementChanges(): Promise<{ changes: RequirementChange[] }> {
  return request('/api/requirements/changes');
}

export async function getTasks(): Promise<{ tasks: TaskItem[] }> {
  return request('/api/tasks');
}

export async function getDecisions(): Promise<{ decisions: DecisionItem[] }> {
  return request('/api/decisions');
}

export async function getCaptureStatus(): Promise<CaptureStatus> {
  return request('/api/capture/status');
}

export async function startCapture(payload: {
  meeting_id?: string;
  title: string;
  date: string;
  speaker?: string;
  microphone?: string;
}): Promise<{ status: string; capture: CaptureStatus }> {
  return request('/api/capture/start', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function stopCapture(): Promise<{ status: string; capture: CaptureStatus }> {
  return request('/api/capture/stop', {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export async function uploadMeeting(
  file: File,
  title: string,
  date: string,
): Promise<{ status: string; meeting_id: string; segments: number }> {
  const query = new URLSearchParams({ title, date });
  const response = await fetch(`${API_BASE}/api/meetings/upload?${query.toString()}`, {
    method: 'POST',
    headers: { 'Content-Type': file.type || 'application/octet-stream' },
    body: file,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data?.message || `上传失败（${response.status}）`);
  }
  return data;
}

export async function compileMinutes(id: string): Promise<{
  status: string;
  minutes_markdown?: string;
  structured?: StructuredData;
}> {
  return request(`/api/meetings/${encodeURIComponent(id)}/minutes/compile`, {
    method: 'POST',
    body: JSON.stringify({ extract_structured: true }),
  });
}

export async function saveMinutes(
  id: string,
  markdown: string,
  exportDocx = true,
): Promise<{ status: string; markdown?: string; docx?: string; message?: string }> {
  return request(`/api/meetings/${encodeURIComponent(id)}/minutes/save`, {
    method: 'POST',
    body: JSON.stringify({ markdown, confirmed: true, export_docx: exportDocx }),
  });
}

export async function exportMinutes(id: string, format = 'docx'): Promise<{ status: string; path?: string }> {
  return request(`/api/meetings/${encodeURIComponent(id)}/minutes/export`, {
    method: 'POST',
    body: JSON.stringify({ format }),
  });
}

export async function mapSpeaker(
  id: string,
  speaker: string,
  name: string,
  role: string,
): Promise<{ status: string }> {
  return request(`/api/meetings/${encodeURIComponent(id)}/speakers`, {
    method: 'POST',
    body: JSON.stringify({ speaker, name, role }),
  });
}

export async function setRequirementStatus(
  requirementId: string,
  status: string,
): Promise<{ status: string; requirement_id: string; requirement_status: string }> {
  return request(`/api/requirements/${encodeURIComponent(requirementId)}/status`, {
    method: 'POST',
    body: JSON.stringify({ status }),
  });
}

export async function setTaskStatus(
  meetingId: string,
  taskId: string,
  status: string,
): Promise<{ status: string; task_id: string; task_status: string }> {
  return request(`/api/tasks/${encodeURIComponent(taskId)}/status`, {
    method: 'POST',
    body: JSON.stringify({ meeting_id: meetingId, status }),
  });
}

export async function extractStructured(id: string): Promise<StructuredData> {
  return request(`/api/meetings/${encodeURIComponent(id)}/structured/extract`, {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export async function getChatSessions(): Promise<{ sessions: ChatSessionSummary[] }> {
  return request('/api/chat/sessions');
}

export async function createChatSession(): Promise<{ status: string; session: ChatSessionDetail }> {
  return request('/api/chat/sessions', {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export async function getChatSession(id: string): Promise<{ status: string; session: ChatSessionDetail }> {
  return request(`/api/chat/sessions/${encodeURIComponent(id)}`);
}

export async function deleteChatSession(id: string): Promise<{ status: string }> {
  return request(`/api/chat/sessions/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
}

export async function chat(message: string, sessionId?: string): Promise<{
  status: string;
  message: string;
  session_id?: string;
  title?: string;
  updated_at?: string;
}> {
  return request('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ message, session_id: sessionId }),
  });
}

export { API_BASE };
