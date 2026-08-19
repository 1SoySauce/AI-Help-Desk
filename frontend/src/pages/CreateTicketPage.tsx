import { useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  createTicket,
  type TicketCategory,
  type TicketPriority,
} from "../api/client";
import { displayLabel } from "../utils/format";

const categories: TicketCategory[] = [
  "hardware",
  "software",
  "network",
  "account_access",
  "security",
  "other",
];
const priorities: TicketPriority[] = ["low", "medium", "high", "urgent"];

export function CreateTicketPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<TicketCategory>("other");
  const [priority, setPriority] = useState<TicketPriority>("medium");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const ticket = await createTicket({ title, description, category, priority });
      navigate(`/tickets/${ticket.id}`, { replace: true });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not create the ticket.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="form-page">
      <div className="page-header">
        <div>
          <span className="eyebrow">New support request</span>
          <h1>Tell us what is happening</h1>
          <p>Include what you expected, what happened, and any troubleshooting already tried.</p>
        </div>
      </div>
      <div className="panel form-panel">
        {error ? <div className="error-message" role="alert">{error}</div> : null}
        <form onSubmit={handleSubmit}>
          <label>
            Short title
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              minLength={3}
              maxLength={160}
              placeholder="Example: Laptop will not connect to office Wi-Fi"
              required
            />
          </label>
          <label>
            Description
            <textarea
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              minLength={10}
              maxLength={10000}
              rows={8}
              required
            />
          </label>
          <div className="form-grid">
            <label>
              Category
              <select value={category} onChange={(event) => setCategory(event.target.value as TicketCategory)}>
                {categories.map((value) => <option value={value} key={value}>{displayLabel(value)}</option>)}
              </select>
            </label>
            <label>
              Priority
              <select value={priority} onChange={(event) => setPriority(event.target.value as TicketPriority)}>
                {priorities.map((value) => <option value={value} key={value}>{displayLabel(value)}</option>)}
              </select>
            </label>
          </div>
          <button type="submit" disabled={submitting}>
            {submitting ? "Creating ticket…" : "Create ticket"}
          </button>
        </form>
      </div>
    </section>
  );
}
