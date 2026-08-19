const configuredApiUrl = import.meta.env.VITE_API_URL?.trim().replace(/\/$/, "");
const API_URL = configuredApiUrl ||
  (import.meta.env.DEV ? "http://localhost:8000/api/v1" : "/api/v1");

export type UserRole = "employee" | "administrator";
export type TicketStatus = "open" | "in_progress" | "resolved" | "closed";
export type TicketPriority = "low" | "medium" | "high" | "urgent";
export type TicketCategory =
  | "hardware"
  | "software"
  | "network"
  | "account_access"
  | "security"
  | "other";
export type AIMode = "mock" | "openai";
export type AIConfidence = "low" | "medium" | "high";
export type AIReviewRating = "helpful" | "partially_helpful" | "not_helpful" | "unsafe";
export type EscalationReason =
  | "administrator_decision"
  | "security_sensitive"
  | "account_sensitive"
  | "lost_or_stolen_equipment"
  | "administrator_privileges"
  | "sensitive_information"
  | "hardware_damage"
  | "low_confidence"
  | "provider_failure"
  | "repeated_ai_attempts"
  | "model_recommendation"
  | "missing_company_knowledge";

export interface HealthResponse {
  status: string;
  service: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active?: boolean;
  created_at?: string;
}

export interface TicketComment {
  id: string;
  body: string;
  created_at: string;
  author: User;
}

export interface AIResponse {
  id: string;
  response_text: string;
  provider: string;
  model: string;
  mode: string;
  confidence: AIConfidence;
  category: string;
  suggested_next_action: string;
  requires_human_assistance: boolean;
  escalation_reason: EscalationReason | null;
  sources: AIResponseSource[];
  created_at: string;
}

export interface AIResponseSource {
  article_id: string;
  title: string;
}

export interface AIReview {
  id: string;
  response_id: string;
  reviewer_id: string;
  rating: AIReviewRating;
  internal_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminAIResponse extends AIResponse {
  review: AIReview | null;
}

export interface AIGenerationAudit {
  id: string;
  ticket_id: string;
  response_id: string | null;
  provider: string;
  model: string;
  mode: string;
  requested_at: string;
  completed_at: string;
  duration_ms: number;
  status: "success" | "failure";
  failure_category: string | null;
  confidence: AIConfidence | null;
  escalation_recommended: boolean;
  knowledge_article_ids: string[];
  redaction_occurred: boolean;
}

export interface Ticket {
  id: string;
  ticket_number: string;
  title: string;
  description: string;
  status: TicketStatus;
  priority: TicketPriority;
  category: TicketCategory;
  creator_id: string;
  creator: User;
  created_at: string;
  updated_at: string;
  ai_assistance_provided: boolean;
  human_assistance_required: boolean;
  is_escalated: boolean;
  escalation_reason: EscalationReason | null;
  ai_attempt_count: number;
  ai_generation_in_progress: boolean;
}

export interface TicketDetail extends Ticket {
  comments: TicketComment[];
  ai_responses: AIResponse[];
}

export interface AdminTicketDetail extends Omit<TicketDetail, "ai_responses"> {
  ai_responses: AdminAIResponse[];
  ai_generation_audits: AIGenerationAudit[];
  latest_ai_failure_category: string | null;
}

export interface TicketDeletionResult {
  message: string;
  ticket_id: string;
}

export interface AIStatus {
  mode: AIMode;
  model: string | null;
  key_configured: boolean;
  provider_status: string;
}

export interface KnowledgeArticle {
  id: string;
  title: string;
  content: string;
  category: string;
  tags: string[];
  is_active: boolean;
  approved_for_ai: boolean;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeArticleInput {
  title: string;
  content: string;
  category: string;
  tags: string[];
  approved_for_ai: boolean;
}

export interface TicketInput {
  title: string;
  description: string;
  priority: TicketPriority;
  category: TicketCategory;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function detailMessage(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === "object" && item !== null && "msg" in item) {
          return String(item.msg);
        }
        return null;
      })
      .filter(Boolean);
    return messages.length ? messages.join(" ") : null;
  }
  return null;
}

async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof URLSearchParams)) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers,
      credentials: "include",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Unable to reach the help desk service. Check your connection and try again.", 0);
  }

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      message = detailMessage(body.detail) ?? message;
    } catch {
      // Keep the safe fallback when the API does not return JSON.
    }
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function getApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { signal });
}

export function registerAccount(payload: {
  email: string;
  full_name: string;
  password: string;
}): Promise<User> {
  return apiRequest<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginAccount(email: string, password: string): Promise<void> {
  const form = new URLSearchParams({ username: email, password });
  await apiRequest("/auth/login", { method: "POST", body: form });
}

export function logoutAccount(): Promise<void> {
  return apiRequest<void>("/auth/logout", { method: "POST" });
}

export function getCurrentUser(): Promise<User> {
  return apiRequest<User>("/auth/me");
}

export function createTicket(payload: TicketInput): Promise<TicketDetail> {
  return apiRequest<TicketDetail>("/tickets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getMyTickets(): Promise<Ticket[]> {
  return apiRequest<Ticket[]>("/tickets");
}

export function getMyTicket(ticketId: string): Promise<TicketDetail> {
  return apiRequest<TicketDetail>(`/tickets/${ticketId}`);
}

export function updateMyTicket(
  ticketId: string,
  payload: Partial<Pick<TicketInput, "title" | "description" | "priority" | "category">>,
): Promise<TicketDetail> {
  return apiRequest<TicketDetail>(`/tickets/${ticketId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function addMyTicketComment(ticketId: string, body: string): Promise<TicketComment> {
  return apiRequest<TicketComment>(`/tickets/${ticketId}/comments`, {
    method: "POST",
    body: JSON.stringify({ body }),
  });
}

export function generateMyTicketAIResponse(ticketId: string): Promise<AIResponse> {
  return apiRequest<AIResponse>(`/tickets/${ticketId}/ai-response`, { method: "POST" });
}

export function getAdministratorTickets(): Promise<Ticket[]> {
  return apiRequest<Ticket[]>("/admin/tickets");
}

export function getAdministratorTicket(ticketId: string): Promise<AdminTicketDetail> {
  return apiRequest<AdminTicketDetail>(`/admin/tickets/${ticketId}`);
}

export function updateAdministratorTicket(
  ticketId: string,
  payload: Partial<Pick<Ticket, "status" | "priority" | "category" | "is_escalated">>,
): Promise<AdminTicketDetail> {
  return apiRequest<AdminTicketDetail>(`/admin/tickets/${ticketId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function closeAdministratorTicket(ticketId: string): Promise<AdminTicketDetail> {
  return apiRequest<AdminTicketDetail>(`/admin/tickets/${ticketId}/close`, {
    method: "POST",
  });
}

export function deleteAdministratorTicket(ticketId: string): Promise<TicketDeletionResult> {
  return apiRequest<TicketDeletionResult>(`/admin/tickets/${ticketId}`, {
    method: "DELETE",
  });
}

export function addAdministratorComment(
  ticketId: string,
  body: string,
): Promise<TicketComment> {
  return apiRequest<TicketComment>(`/admin/tickets/${ticketId}/comments`, {
    method: "POST",
    body: JSON.stringify({ body }),
  });
}

export function getAIStatus(): Promise<AIStatus> {
  return apiRequest<AIStatus>("/admin/ai/status");
}

export function getKnowledgeArticles(): Promise<KnowledgeArticle[]> {
  return apiRequest<KnowledgeArticle[]>("/admin/knowledge-articles");
}

export function createKnowledgeArticle(
  payload: KnowledgeArticleInput,
): Promise<KnowledgeArticle> {
  return apiRequest<KnowledgeArticle>("/admin/knowledge-articles", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateKnowledgeArticle(
  articleId: string,
  payload: Partial<KnowledgeArticleInput & Pick<KnowledgeArticle, "is_active">>,
): Promise<KnowledgeArticle> {
  return apiRequest<KnowledgeArticle>(`/admin/knowledge-articles/${articleId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function reviewAIResponse(
  responseId: string,
  payload: { rating: AIReviewRating; internal_note: string | null },
): Promise<AIReview> {
  return apiRequest<AIReview>(`/admin/ai/responses/${responseId}/review`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}
