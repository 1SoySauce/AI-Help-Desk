import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  createKnowledgeArticle,
  getAIStatus,
  getAdministratorTickets,
  getKnowledgeArticles,
  updateKnowledgeArticle,
  type AIStatus,
  type KnowledgeArticle,
  type Ticket,
} from "../api/client";
import { TicketList } from "../components/TicketList";
import { displayLabel, formatDate } from "../utils/format";

export function AgentDashboardPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [aiStatus, setAIStatus] = useState<AIStatus | null>(null);
  const [articles, setArticles] = useState<KnowledgeArticle[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingArticle, setSavingArticle] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [articleTitle, setArticleTitle] = useState("");
  const [articleContent, setArticleContent] = useState("");
  const [articleCategory, setArticleCategory] = useState("");
  const [articleTags, setArticleTags] = useState("");
  const [approvedForAI, setApprovedForAI] = useState(false);

  useEffect(() => {
    const state = location.state as { flash?: unknown } | null;
    if (typeof state?.flash !== "string") return;
    setSuccess(state.flash);
    navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, location.state, navigate]);

  const loadDashboard = useCallback(async () => {
    const [ticketItems, status, articleItems] = await Promise.all([
      getAdministratorTickets(),
      getAIStatus(),
      getKnowledgeArticles(),
    ]);
    setTickets(ticketItems);
    setAIStatus(status);
    setArticles(articleItems);
  }, []);

  useEffect(() => {
    let active = true;
    loadDashboard()
      .catch((caught) => {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load the administrator workspace.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [loadDashboard]);

  function resetArticleForm() {
    setEditingId(null);
    setArticleTitle("");
    setArticleContent("");
    setArticleCategory("");
    setArticleTags("");
    setApprovedForAI(false);
  }

  function startEditing(article: KnowledgeArticle) {
    setEditingId(article.id);
    setArticleTitle(article.title);
    setArticleContent(article.content);
    setArticleCategory(article.category);
    setArticleTags(article.tags.join(", "));
    setApprovedForAI(article.approved_for_ai);
    setError("");
    setSuccess("");
  }

  async function handleArticleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSavingArticle(true);
    setError("");
    setSuccess("");
    const payload = {
      title: articleTitle,
      content: articleContent,
      category: articleCategory,
      tags: articleTags.split(",").map((tag) => tag.trim()).filter(Boolean),
      approved_for_ai: approvedForAI,
    };
    try {
      if (editingId) {
        await updateKnowledgeArticle(editingId, payload);
        setSuccess("Knowledge article updated.");
      } else {
        await createKnowledgeArticle(payload);
        setSuccess("Knowledge article created.");
      }
      resetArticleForm();
      setArticles(await getKnowledgeArticles());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save the knowledge article.");
    } finally {
      setSavingArticle(false);
    }
  }

  async function archiveArticle(article: KnowledgeArticle) {
    setError("");
    setSuccess("");
    try {
      await updateKnowledgeArticle(article.id, { is_active: false });
      setArticles(await getKnowledgeArticles());
      if (editingId === article.id) resetArticleForm();
      setSuccess("Knowledge article archived and removed from AI retrieval.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not archive the article.");
    }
  }

  return (
    <section>
      <div className="page-header">
        <div>
          <span className="eyebrow">Administrator workspace</span>
          <h1>AI oversight and support queue</h1>
          <p>Review human-attention tickets, provider status, and approved company guidance.</p>
        </div>
      </div>
      {error ? <div className="error-message" role="alert">{error}</div> : null}
      {success ? <div className="success-message" role="status">{success}</div> : null}
      {loading ? (
        <div className="panel loading-state">Loading the administrator workspace…</div>
      ) : (
        <>
          <section className="panel ai-status-panel" aria-labelledby="ai-status-heading">
            <div>
              <span className="eyebrow">Runtime configuration</span>
              <h2 id="ai-status-heading">AI provider status</h2>
            </div>
            {aiStatus ? (
              <dl className="status-grid">
                <div><dt>Active mode</dt><dd>{aiStatus.mode === "openai" ? "Live OpenAI" : "Mock / offline"}</dd></div>
                <div><dt>Model</dt><dd>{aiStatus.model ?? "Not configured"}</dd></div>
                <div><dt>API key</dt><dd>{aiStatus.key_configured ? "Configured" : "Not configured"}</dd></div>
                <div><dt>Provider</dt><dd>{displayLabel(aiStatus.provider_status)}</dd></div>
              </dl>
            ) : <p className="muted">AI status is unavailable.</p>}
          </section>

          <section className="admin-section">
            <div className="section-title">
              <span className="eyebrow">Human attention</span>
              <h2>All support tickets</h2>
            </div>
            <TicketList
              tickets={tickets}
              detailBasePath="/admin/tickets"
              emptyMessage="There are no support tickets in the queue."
            />
          </section>

          <section className="admin-section knowledge-layout" aria-labelledby="knowledge-heading">
            <form className="panel knowledge-form" onSubmit={handleArticleSubmit}>
              <span className="eyebrow">Approved grounding</span>
              <h2 id="knowledge-heading">{editingId ? "Edit knowledge article" : "Create knowledge article"}</h2>
              <label>
                Title
                <input value={articleTitle} onChange={(event) => setArticleTitle(event.target.value)} minLength={3} maxLength={200} required />
              </label>
              <label>
                Category
                <input value={articleCategory} onChange={(event) => setArticleCategory(event.target.value)} minLength={2} maxLength={80} required />
              </label>
              <label>
                Tags <small>Comma separated</small>
                <input value={articleTags} onChange={(event) => setArticleTags(event.target.value)} maxLength={1000} />
              </label>
              <label>
                Content
                <textarea value={articleContent} onChange={(event) => setArticleContent(event.target.value)} rows={10} minLength={20} maxLength={50000} required />
              </label>
              <label className="checkbox-label">
                <input type="checkbox" checked={approvedForAI} onChange={(event) => setApprovedForAI(event.target.checked)} />
                <span className="checkbox-copy">
                  <span>Approved for AI use</span>
                  <small>Only active, approved articles can be sent as short reference excerpts.</small>
                </span>
              </label>
              <div className="button-row">
                <button type="submit" disabled={savingArticle}>{savingArticle ? "Saving…" : editingId ? "Save article" : "Create article"}</button>
                {editingId ? <button type="button" className="text-button" onClick={resetArticleForm}>Cancel</button> : null}
              </div>
            </form>

            <div className="knowledge-list">
              {articles.length ? articles.map((article) => (
                <article className={`panel knowledge-card ${article.is_active ? "" : "archived"}`} key={article.id}>
                  <div className="section-heading">
                    <div>
                      <span className="eyebrow">{article.category}</span>
                      <h3>{article.title}</h3>
                    </div>
                    <span className={`badge ${article.approved_for_ai && article.is_active ? "status-resolved" : "status-closed"}`}>
                      {!article.is_active ? "Archived" : article.approved_for_ai ? "AI approved" : "Not approved"}
                    </span>
                  </div>
                  <p>{article.content}</p>
                  {article.tags.length ? <p className="muted">Tags: {article.tags.join(", ")}</p> : null}
                  <p className="muted">Updated {formatDate(article.updated_at)}</p>
                  <div className="button-row">
                    <button type="button" className="secondary-button" onClick={() => startEditing(article)}>Edit</button>
                    {article.is_active ? <button type="button" className="danger-button" onClick={() => archiveArticle(article)}>Archive</button> : null}
                  </div>
                </article>
              )) : <div className="panel empty-state">No knowledge articles have been created.</div>}
            </div>
          </section>
        </>
      )}
    </section>
  );
}
