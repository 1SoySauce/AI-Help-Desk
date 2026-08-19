import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import {
  addAdministratorComment,
  addMyTicketComment,
  closeAdministratorTicket,
  deleteAdministratorTicket,
  getAdministratorTicket,
  getMyTicket,
  generateMyTicketAIResponse,
  reviewAIResponse,
  updateAdministratorTicket,
  updateMyTicket,
  type AdminAIResponse,
  type AdminTicketDetail,
  type AIReviewRating,
  type TicketCategory,
  type TicketDetail,
  type TicketPriority,
  type TicketStatus,
} from "../api/client";
import { displayLabel, formatDate } from "../utils/format";

const categories: TicketCategory[] = [
  "hardware",
  "software",
  "network",
  "account_access",
  "security",
  "other",
];
const priorities: TicketPriority[] = ["low", "medium", "high", "urgent"];
const statuses: TicketStatus[] = ["open", "in_progress", "resolved", "closed"];

interface TicketDetailPageProps {
  adminView?: boolean;
}

export function TicketDetailPage({ adminView = false }: TicketDetailPageProps) {
  const { ticketId } = useParams();
  const navigate = useNavigate();
  const deleteDialogRef = useRef<HTMLDivElement>(null);
  const deleteTriggerRef = useRef<HTMLButtonElement>(null);
  const [ticket, setTicket] = useState<TicketDetail | AdminTicketDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [commenting, setCommenting] = useState(false);
  const [closing, setClosing] = useState(false);
  const [confirmingClose, setConfirmingClose] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [generatingAI, setGeneratingAI] = useState(false);
  const [reviewingAI, setReviewingAI] = useState<string | null>(null);
  const [reviewDrafts, setReviewDrafts] = useState<Record<string, { rating: AIReviewRating; note: string }>>({});
  const [error, setError] = useState("");
  const [aiError, setAIError] = useState("");
  const [success, setSuccess] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<TicketCategory>("other");
  const [priority, setPriority] = useState<TicketPriority>("medium");
  const [ticketStatus, setTicketStatus] = useState<TicketStatus>("open");
  const [comment, setComment] = useState("");
  const [isEscalated, setIsEscalated] = useState(false);

  useEffect(() => {
    if (!confirmingDelete) return;
    const dialog = deleteDialogRef.current;
    dialog?.querySelector<HTMLButtonElement>("button")?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !deleting) {
        setConfirmingDelete(false);
        deleteTriggerRef.current?.focus();
      }
      if (event.key !== "Tab" || !dialog) return;
      const controls = Array.from(
        dialog.querySelectorAll<HTMLElement>("button:not([disabled])"),
      );
      if (!controls.length) return;
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [confirmingDelete, deleting]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setTicket(null);
    setError("");
    if (!ticketId) {
      setError("Ticket ID is missing.");
      setLoading(false);
      return;
    }
    const request = adminView
      ? getAdministratorTicket(ticketId)
      : getMyTicket(ticketId);
    request
      .then((item) => {
        if (!active) return;
        setTicket(item);
        setTitle(item.title);
        setDescription(item.description);
        setCategory(item.category);
        setPriority(item.priority);
        setTicketStatus(item.status);
        setIsEscalated(item.is_escalated);
      })
      .catch((caught) => {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load the ticket.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [adminView, ticketId]);

  async function handleUpdate(event: React.FormEvent) {
    event.preventDefault();
    if (!ticketId) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = adminView
        ? await updateAdministratorTicket(ticketId, {
            status: ticketStatus,
            is_escalated: isEscalated,
            priority,
            category,
          })
        : await updateMyTicket(ticketId, { title, description, priority, category });
      setTicket(updated);
      setTitle(updated.title);
      setDescription(updated.description);
      setCategory(updated.category);
      setPriority(updated.priority);
      setTicketStatus(updated.status);
      setIsEscalated(updated.is_escalated);
      setSuccess("Ticket updated.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update the ticket.");
    } finally {
      setSaving(false);
    }
  }

  async function handleGenerateAI() {
    if (!ticketId) return;
    setGeneratingAI(true);
    setError("");
    setAIError("");
    setSuccess("");
    try {
      const generated = await generateMyTicketAIResponse(ticketId);
      setTicket((current) => current ? {
        ...current,
        ai_responses: [...current.ai_responses, generated],
        ai_assistance_provided: true,
        human_assistance_required:
          current.is_escalated || generated.requires_human_assistance,
        updated_at: generated.created_at,
      } : current);
      setSuccess("AI troubleshooting response generated.");
    } catch (caught) {
      setAIError(caught instanceof Error ? caught.message : "AI assistance is unavailable.");
      try {
        setTicket(await getMyTicket(ticketId));
      } catch {
        // Preserve the generation error if the status refresh also fails.
      }
    } finally {
      setGeneratingAI(false);
    }
  }

  async function handleReview(response: AdminAIResponse) {
    if (!ticketId || !adminView) return;
    const draft = reviewDrafts[response.id] ?? {
      rating: response.review?.rating ?? "helpful",
      note: response.review?.internal_note ?? "",
    };
    setReviewingAI(response.id);
    setAIError("");
    setSuccess("");
    try {
      await reviewAIResponse(response.id, {
        rating: draft.rating,
        internal_note: draft.note.trim() || null,
      });
      setTicket(await getAdministratorTicket(ticketId));
      setSuccess("AI response review saved.");
    } catch (caught) {
      setAIError(caught instanceof Error ? caught.message : "Could not save the AI review.");
    } finally {
      setReviewingAI(null);
    }
  }

  async function handleCloseTicket() {
    if (!ticketId || !adminView) return;
    if (!confirmingClose) {
      setConfirmingClose(true);
      setSuccess("");
      return;
    }
    setClosing(true);
    setError("");
    setSuccess("");
    try {
      const closed = await closeAdministratorTicket(ticketId);
      setTicket(closed);
      setTicketStatus(closed.status);
      setConfirmingClose(false);
      setSuccess("Ticket closed. Employees can no longer edit, comment, or request AI assistance.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not close the ticket.");
    } finally {
      setClosing(false);
    }
  }

  async function handleDeleteTicket() {
    if (!ticketId || !adminView || deleting || !ticket) return;
    setDeleting(true);
    setError("");
    setSuccess("");
    try {
      await deleteAdministratorTicket(ticketId);
      navigate("/admin", {
        replace: true,
        state: { flash: `${ticket.ticket_number} was permanently deleted.` },
      });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not delete the ticket.");
      setConfirmingDelete(false);
      deleteTriggerRef.current?.focus();
    } finally {
      setDeleting(false);
    }
  }

  async function handleComment(event: React.FormEvent) {
    event.preventDefault();
    if (!ticketId || !comment.trim()) return;
    setCommenting(true);
    setError("");
    setSuccess("");
    try {
      if (adminView) {
        await addAdministratorComment(ticketId, comment);
      } else {
        await addMyTicketComment(ticketId, comment);
      }
      const refreshed = adminView
        ? await getAdministratorTicket(ticketId)
        : await getMyTicket(ticketId);
      setTicket(refreshed);
      setComment("");
      setSuccess("Comment added.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not add the comment.");
    } finally {
      setCommenting(false);
    }
  }

  if (loading) return <div className="panel loading-state">Loading ticket…</div>;
  if (!ticket) {
    return <div className="panel error-message" role="alert">{error || "Ticket not found."}</div>;
  }

  const employeeCanEdit = !adminView && ticket.status === "open";
  const employeeCanComment = !adminView && ticket.status !== "closed";
  const hasUnsavedTicketChanges = !adminView && (
    title !== ticket.title ||
    description !== ticket.description ||
    category !== ticket.category ||
    priority !== ticket.priority
  );
  const adminTicket = adminView ? ticket as AdminTicketDetail : null;

  return (
    <section>
      <div className="breadcrumb">
        <Link to={adminView ? "/admin" : "/dashboard"}>
          ← {adminView ? "Admin queue" : "My tickets"}
        </Link>
      </div>
      <div className="ticket-detail-header">
        <div>
          <span className="eyebrow">{ticket.ticket_number}</span>
          <h1>{ticket.title}</h1>
          <p>Created {formatDate(ticket.created_at)} by {ticket.creator.full_name}</p>
        </div>
        <span className={`badge large status-${ticket.status}`}>{displayLabel(ticket.status)}</span>
      </div>

      {error ? <div className="error-message" role="alert">{error}</div> : null}
      {success ? <div className="success-message" role="status">{success}</div> : null}

      <div className="detail-grid">
        <div className="detail-main">
          <article className="panel ticket-description">
            <h2>Description</h2>
            <p>{ticket.description}</p>
          </article>

          <section
            className="panel ai-panel"
            aria-labelledby="ai-assistance-heading"
            aria-busy={generatingAI}
          >
            <div className="section-heading">
              <div>
                <span className="eyebrow">AI assistant</span>
                <h2 id="ai-assistance-heading">Initial troubleshooting</h2>
              </div>
              {!adminView && ticket.status !== "closed" ? (
                <button
                  type="button"
                  onClick={handleGenerateAI}
                  disabled={generatingAI || saving || hasUnsavedTicketChanges}
                  aria-describedby="ai-assistance-note"
                >
                  {generatingAI ? "Generating…" : ticket.ai_assistance_provided ? "Generate another response" : "Get AI assistance"}
                </button>
              ) : null}
            </div>
            <p className="muted ai-assistance-note" id="ai-assistance-note">
              {hasUnsavedTicketChanges ? "Save your ticket changes before requesting AI assistance. " : ""}
              Automated guidance may be incomplete. Do not share passwords, access tokens, or other secrets.
            </p>
            {generatingAI ? (
              <p className="muted ai-loading" role="status" aria-live="polite">
                Analyzing the ticket and preparing troubleshooting steps…
              </p>
            ) : null}
            {aiError ? <div className="error-message ai-error" role="alert">{aiError}</div> : null}
            {ticket.ai_responses.length ? ticket.ai_responses.map((item) => {
              const adminResponse = adminView && "review" in item ? item as AdminAIResponse : null;
              const reviewDraft = adminResponse ? reviewDrafts[item.id] ?? {
                rating: adminResponse.review?.rating ?? "helpful",
                note: adminResponse.review?.internal_note ?? "",
              } : null;
              return (
                <article className="ai-response" key={item.id}>
                  <div>
                    <span className="message-author">
                      <strong>AI assistant</strong>
                      <span className="author-type ai-author-type">
                        {item.mode === "openai" ? "Live OpenAI" : item.mode === "mock" ? "Mock mode" : displayLabel(item.mode)}
                      </span>
                    </span>
                    <time dateTime={item.created_at}>{formatDate(item.created_at)}</time>
                  </div>
                  <p>{item.response_text}</p>
                  <dl className="ai-response-metadata">
                    <div><dt>Confidence</dt><dd>{displayLabel(item.confidence)} estimate</dd></div>
                    <div><dt>Category</dt><dd>{displayLabel(item.category)}</dd></div>
                    <div><dt>Model</dt><dd>{item.model}</dd></div>
                  </dl>
                  <p className="suggested-action"><strong>Suggested next action:</strong> {item.suggested_next_action}</p>
                  {item.sources.length ? (
                    <div className="knowledge-sources">
                      <strong>Approved knowledge used</strong>
                      <ul>{item.sources.map((source) => <li key={source.article_id}>{source.title}</li>)}</ul>
                    </div>
                  ) : <p className="muted source-note">No approved knowledge article was used.</p>}
                  {item.requires_human_assistance ? (
                    <p className="response-escalation-note">
                      Human assistance is recommended{item.escalation_reason ? `: ${displayLabel(item.escalation_reason)}` : "."}
                    </p>
                  ) : null}
                  {adminResponse && reviewDraft ? (
                    <div className="ai-review-control">
                      <h3>Administrator review</h3>
                      <label>
                        Rating
                        <select
                          value={reviewDraft.rating}
                          onChange={(event) => setReviewDrafts((current) => ({
                            ...current,
                            [item.id]: { ...reviewDraft, rating: event.target.value as AIReviewRating },
                          }))}
                        >
                          {(["helpful", "partially_helpful", "not_helpful", "unsafe"] as AIReviewRating[]).map((rating) => (
                            <option value={rating} key={rating}>{displayLabel(rating)}</option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Internal note
                        <textarea
                          rows={3}
                          maxLength={2000}
                          value={reviewDraft.note}
                          onChange={(event) => setReviewDrafts((current) => ({
                            ...current,
                            [item.id]: { ...reviewDraft, note: event.target.value },
                          }))}
                        />
                      </label>
                      <button type="button" onClick={() => handleReview(adminResponse)} disabled={reviewingAI === item.id}>
                        {reviewingAI === item.id ? "Saving review…" : "Save AI review"}
                      </button>
                    </div>
                  ) : null}
                </article>
              );
            }) : <p className="muted">No AI response has been generated.</p>}
            <dl className="assistance-summary" aria-label="Assistance and escalation status">
              <div>
                <dt>AI assistance</dt>
                <dd>{ticket.ai_assistance_provided ? "Provided" : "Not provided"}</dd>
              </div>
              <div className={ticket.human_assistance_required ? "required" : ""}>
                <dt>Human assistance</dt>
                <dd>{ticket.human_assistance_required ? "Required" : "Not currently required"}</dd>
              </div>
              <div className={ticket.is_escalated ? "escalated" : ""}>
                <dt>Escalation</dt>
                <dd>{ticket.is_escalated ? "Escalated" : "Not escalated"}</dd>
              </div>
              <div className={ticket.escalation_reason ? "required" : ""}>
                <dt>Reason</dt>
                <dd>{ticket.escalation_reason ? displayLabel(ticket.escalation_reason) : "None"}</dd>
              </div>
            </dl>
          </section>

          <section className="panel comments-panel">
            <h2>Additional information</h2>
            {ticket.comments.length ? (
              <div className="comment-list">
                {ticket.comments.map((item) => (
                  <article className="comment" key={item.id}>
                    <div>
                      <span className="message-author">
                        <strong>{item.author.full_name}</strong>
                        <span className={`author-type author-${item.author.role}`}>
                          {item.author.role === "administrator" ? "Administrator" : "Employee"}
                        </span>
                      </span>
                      <time dateTime={item.created_at}>{formatDate(item.created_at)}</time>
                    </div>
                    <p>{item.body}</p>
                  </article>
                ))}
              </div>
            ) : (
              <p className="muted">No comments have been added.</p>
            )}
            {adminView || employeeCanComment ? (
              <form onSubmit={handleComment}>
                <label>
                  Add a comment
                  <textarea
                    rows={4}
                    maxLength={5000}
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                    disabled={commenting}
                    required
                  />
                </label>
                <button type="submit" disabled={commenting || !comment.trim()}>
                  {commenting ? "Adding…" : "Add comment"}
                </button>
              </form>
            ) : (
              <div className="notice compact">Closed tickets cannot receive new employee comments.</div>
            )}
          </section>
        </div>

        <aside className="panel ticket-controls">
          <h2>{adminView ? "Manage workflow" : "Ticket details"}</h2>
          {adminView ? (
            <p className="muted creator-details">
              <strong>{ticket.creator.full_name}</strong><br />{ticket.creator.email}
            </p>
          ) : null}
          <form onSubmit={handleUpdate} aria-busy={saving}>
            {!adminView ? (
              <>
                <label>
                  Title
                  <input
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    disabled={!employeeCanEdit || saving || generatingAI}
                    minLength={3}
                    maxLength={160}
                    required
                  />
                </label>
                <label>
                  Description
                  <textarea
                    rows={7}
                    value={description}
                    onChange={(event) => setDescription(event.target.value)}
                    disabled={!employeeCanEdit || saving || generatingAI}
                    minLength={10}
                    maxLength={10000}
                    required
                  />
                </label>
              </>
            ) : (
              <label>
                Status
                <select
                  value={ticketStatus}
                  onChange={(event) => setTicketStatus(event.target.value as TicketStatus)}
                  disabled={saving || closing}
                >
                  {statuses.map((value) => <option value={value} key={value}>{displayLabel(value)}</option>)}
                </select>
              </label>
            )}
            <label>
              Priority
              <select
                value={priority}
                onChange={(event) => setPriority(event.target.value as TicketPriority)}
                disabled={saving || closing || generatingAI || (!adminView && !employeeCanEdit)}
              >
                {priorities.map((value) => <option value={value} key={value}>{displayLabel(value)}</option>)}
              </select>
            </label>
            <label>
              Category
              <select
                value={category}
                onChange={(event) => setCategory(event.target.value as TicketCategory)}
                disabled={saving || closing || generatingAI || (!adminView && !employeeCanEdit)}
              >
                {categories.map((value) => <option value={value} key={value}>{displayLabel(value)}</option>)}
              </select>
            </label>
            {adminView ? (
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={isEscalated}
                  onChange={(event) => setIsEscalated(event.target.checked)}
                  disabled={saving || closing}
                  aria-describedby="escalation-help"
                />
                <span className="checkbox-copy">
                  <span>Ticket is escalated</span>
                  <small id="escalation-help">
                    Marks the ticket as handed to human support; AI cannot change this setting.
                  </small>
                </span>
              </label>
            ) : null}
            {adminView || employeeCanEdit ? (
              <button type="submit" disabled={saving || closing || generatingAI}>
                {saving ? "Saving…" : "Save changes"}
              </button>
            ) : (
              <div className="notice compact">Only open tickets can be edited by employees.</div>
            )}
          </form>
          {adminView ? (
            <div className="close-ticket-control">
              {ticket.status === "closed" ? (
                <p className="notice compact">This ticket is closed.</p>
              ) : (
                <>
                  <button
                    type="button"
                    className="danger-button"
                    onClick={handleCloseTicket}
                    disabled={closing || saving || generatingAI}
                  >
                    {closing ? "Closing…" : confirmingClose ? "Confirm close ticket" : "Close ticket"}
                  </button>
                  {confirmingClose ? (
                    <button
                      type="button"
                      className="text-button"
                      onClick={() => setConfirmingClose(false)}
                      disabled={closing}
                    >
                      Cancel
                    </button>
                  ) : null}
                </>
              )}
            </div>
          ) : null}
          {adminView ? (
            <div className="danger-zone">
              <h3>Danger zone</h3>
              <p className="muted">
                Permanent deletion removes this ticket, its comments, AI responses,
                reviews, and generation history.
              </p>
              <button
                ref={deleteTriggerRef}
                type="button"
                className="danger-button"
                onClick={() => {
                  setConfirmingDelete(true);
                  setError("");
                  setSuccess("");
                }}
                disabled={deleting || saving || closing || generatingAI}
              >
                Delete ticket permanently
              </button>
            </div>
          ) : null}
          <dl className="metadata-list">
            <div><dt>Created</dt><dd>{formatDate(ticket.created_at)}</dd></div>
            <div><dt>Last updated</dt><dd>{formatDate(ticket.updated_at)}</dd></div>
            {adminTicket ? (
              <>
                <div><dt>AI attempts</dt><dd>{adminTicket.ai_attempt_count}</dd></div>
                <div><dt>Generation</dt><dd>{adminTicket.ai_generation_in_progress ? "In progress" : "Idle"}</dd></div>
                <div><dt>Last AI failure</dt><dd>{adminTicket.latest_ai_failure_category ? displayLabel(adminTicket.latest_ai_failure_category) : "None"}</dd></div>
                {adminTicket.ai_generation_audits.length ? (
                  <div>
                    <dt>Latest audit</dt>
                    <dd>
                      {displayLabel(adminTicket.ai_generation_audits.at(-1)?.status ?? "unknown")}
                      {adminTicket.ai_generation_audits.at(-1)?.redaction_occurred ? " · redacted" : ""}
                    </dd>
                  </div>
                ) : null}
              </>
            ) : null}
          </dl>
        </aside>
      </div>
      {adminView && confirmingDelete ? (
        <div className="dialog-backdrop">
          <div
            ref={deleteDialogRef}
            className="confirmation-dialog"
            role="dialog"
            aria-modal="true"
            aria-busy={deleting}
            aria-labelledby="delete-dialog-title"
            aria-describedby="delete-dialog-description"
          >
            <span className="eyebrow destructive-label">Permanent action</span>
            <h2 id="delete-dialog-title">Delete {ticket.ticket_number}?</h2>
            <p id="delete-dialog-description">
              <strong>{ticket.title}</strong> and all of its comments, AI responses,
              reviews, and generation history will be permanently deleted. This cannot
              be undone.
            </p>
            <div className="dialog-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => {
                  setConfirmingDelete(false);
                  deleteTriggerRef.current?.focus();
                }}
                disabled={deleting}
              >
                Cancel
              </button>
              <button
                type="button"
                className="danger-button"
                onClick={handleDeleteTicket}
                disabled={deleting}
              >
                {deleting ? "Deleting…" : "Yes, permanently delete"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
