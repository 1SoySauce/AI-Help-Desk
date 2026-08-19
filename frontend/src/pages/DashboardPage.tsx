import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getMyTickets, type Ticket } from "../api/client";
import { TicketList } from "../components/TicketList";

export function DashboardPage() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getMyTickets()
      .then((items) => {
        if (active) setTickets(items);
      })
      .catch((caught) => {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load tickets.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section>
      <div className="page-header">
        <div>
          <span className="eyebrow">Your support history</span>
          <h1>My tickets</h1>
          <p>Only tickets created by your account appear here.</p>
        </div>
        <Link className="button-link" to="/tickets/new">Create ticket</Link>
      </div>
      {error ? <div className="error-message" role="alert">{error}</div> : null}
      {loading ? (
        <div className="panel loading-state">Loading your tickets…</div>
      ) : (
        <TicketList
          tickets={tickets}
          detailBasePath="/tickets"
          emptyMessage="You have not created any tickets yet."
        />
      )}
    </section>
  );
}
