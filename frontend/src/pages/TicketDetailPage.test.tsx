import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "../api/client";
import { TicketDetailPage } from "./TicketDetailPage";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return {
    ...actual,
    deleteAdministratorTicket: vi.fn(),
    getAdministratorTicket: vi.fn(),
    getMyTicket: vi.fn(),
  };
});

const ticket: api.AdminTicketDetail = {
  id: "f44ca92b-0781-4447-8fa0-66f5ade7c593",
  ticket_number: "HD-PORTFOLIO01",
  title: "Demo laptop will not start",
  description: "The demo laptop does not start after a safe fake update.",
  status: "open",
  priority: "high",
  category: "hardware",
  creator_id: "6bc6fe12-f90b-4b9d-a41a-8bb1b092710b",
  creator: {
    id: "6bc6fe12-f90b-4b9d-a41a-8bb1b092710b",
    email: "employee@example.invalid",
    full_name: "Demo Employee",
    role: "employee",
  },
  created_at: "2026-08-19T12:00:00Z",
  updated_at: "2026-08-19T12:00:00Z",
  ai_assistance_provided: false,
  human_assistance_required: false,
  is_escalated: false,
  escalation_reason: null,
  ai_attempt_count: 0,
  ai_generation_in_progress: false,
  comments: [],
  ai_responses: [],
  ai_generation_audits: [],
  latest_ai_failure_category: null,
};

function renderTicket(adminView: boolean) {
  const path = adminView ? `/admin/tickets/${ticket.id}` : `/tickets/${ticket.id}`;
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="admin/tickets/:ticketId" element={<TicketDetailPage adminView />} />
        <Route path="tickets/:ticketId" element={<TicketDetailPage />} />
        <Route path="admin" element={<p>Administrator queue</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("administrator ticket deletion", () => {
  beforeEach(() => {
    vi.mocked(api.getAdministratorTicket).mockResolvedValue(ticket);
    vi.mocked(api.getMyTicket).mockResolvedValue(ticket);
    vi.mocked(api.deleteAdministratorTicket).mockResolvedValue({
      message: "Ticket permanently deleted",
      ticket_id: ticket.id,
    });
  });

  it("shows deletion only in the administrator view and cancel keeps the ticket", async () => {
    const user = userEvent.setup();
    renderTicket(true);
    const deleteButton = await screen.findByRole("button", { name: "Delete ticket permanently" });
    await user.click(deleteButton);
    expect(screen.getByRole("dialog", { name: `Delete ${ticket.ticket_number}?` })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(api.deleteAdministratorTicket).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { name: ticket.title })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("hides deletion from an employee ticket view", async () => {
    renderTicket(false);
    await screen.findByRole("heading", { name: ticket.title });
    expect(screen.queryByRole("button", { name: /delete ticket permanently/i })).not.toBeInTheDocument();
  });

  it("confirms once, sends the ticket id, and leaves the deleted view", async () => {
    const user = userEvent.setup();
    renderTicket(true);
    await user.click(await screen.findByRole("button", { name: "Delete ticket permanently" }));
    await user.click(screen.getByRole("button", { name: "Yes, permanently delete" }));

    await waitFor(() => expect(api.deleteAdministratorTicket).toHaveBeenCalledOnce());
    expect(api.deleteAdministratorTicket).toHaveBeenCalledWith(ticket.id);
    expect(await screen.findByText("Administrator queue")).toBeVisible();
    expect(screen.queryByRole("heading", { name: ticket.title })).not.toBeInTheDocument();
  });

  it("shows an API error and keeps the ticket visible", async () => {
    vi.mocked(api.deleteAdministratorTicket).mockRejectedValue(
      new api.ApiError("Deletion service is unavailable", 503),
    );
    const user = userEvent.setup();
    renderTicket(true);
    await user.click(await screen.findByRole("button", { name: "Delete ticket permanently" }));
    await user.click(screen.getByRole("button", { name: "Yes, permanently delete" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Deletion service is unavailable");
    expect(screen.getByRole("heading", { name: ticket.title })).toBeVisible();
  });
});
