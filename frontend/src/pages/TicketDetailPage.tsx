import { useParams } from "react-router-dom";

import { PhaseNotice } from "../components/PhaseNotice";

interface TicketDetailPageProps {
  agentView?: boolean;
}

export function TicketDetailPage({ agentView = false }: TicketDetailPageProps) {
  const { ticketId } = useParams();
  const audience = agentView ? "Agent" : "User";

  return (
    <PhaseNotice
      title={`${audience} ticket detail${ticketId ? `: ${ticketId}` : ""}`}
      description="The activity timeline, comments, status, assignment, and AI analysis will be connected after the ticket API exists."
    />
  );
}

