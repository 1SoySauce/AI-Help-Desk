import { PhaseNotice } from "../components/PhaseNotice";

export function DashboardPage() {
  return (
    <PhaseNotice
      title="My support tickets"
      description="Users will see only their own ticket number, title, category, priority, status, and creation date here."
    />
  );
}

