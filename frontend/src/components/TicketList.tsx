import { Link } from "react-router-dom";

import type { Ticket } from "../api/client";
import { displayLabel, formatDate } from "../utils/format";

interface TicketListProps {
  tickets: Ticket[];
  detailBasePath: string;
  emptyMessage: string;
}

function assistanceLabel(ticket: Ticket): string {
  if (ticket.is_escalated) return "Escalated";
  if (ticket.human_assistance_required) return "Human required";
  if (ticket.ai_assistance_provided) return "AI provided";
  return "Not requested";
}

export function TicketList({ tickets, detailBasePath, emptyMessage }: TicketListProps) {
  if (!tickets.length) {
    return <div className="panel empty-state">{emptyMessage}</div>;
  }

  return (
    <div className="panel table-panel">
      <div className="ticket-table">
        <div className="ticket-row ticket-heading" aria-hidden="true">
          <span>Ticket</span>
          <span>Category</span>
          <span>Priority</span>
          <span>Status</span>
          <span>Assistance</span>
          <span>Updated</span>
        </div>
        <div role="list" aria-label="Support tickets">
          {tickets.map((ticket) => (
            <div className="ticket-list-item" role="listitem" key={ticket.id}>
              <Link
                className="ticket-row"
                to={`${detailBasePath}/${ticket.id}`}
              >
                <span>
                  <strong>{ticket.title}</strong>
                  <small>{ticket.ticket_number}</small>
                </span>
                <span><span className="visually-hidden">Category: </span>{displayLabel(ticket.category)}</span>
                <span className={`badge priority-${ticket.priority}`}>
                  <span className="visually-hidden">Priority: </span>{displayLabel(ticket.priority)}
                </span>
                <span className={`badge status-${ticket.status}`}>
                  <span className="visually-hidden">Status: </span>{displayLabel(ticket.status)}
                </span>
                <span className={`badge assistance-${ticket.is_escalated || ticket.human_assistance_required ? "required" : "normal"}`}>
                  <span className="visually-hidden">Assistance: </span>{assistanceLabel(ticket)}
                </span>
                <span><span className="visually-hidden">Updated: </span>{formatDate(ticket.updated_at)}</span>
              </Link>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
