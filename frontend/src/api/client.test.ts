import { afterEach, describe, expect, it, vi } from "vitest";

import { deleteAdministratorTicket } from "./client";

describe("deleteAdministratorTicket", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("sends one credentialed DELETE request to the administrator endpoint", async () => {
    const request = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          message: "Ticket permanently deleted",
          ticket_id: "ticket-123",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", request);

    await deleteAdministratorTicket("ticket-123");

    expect(request).toHaveBeenCalledOnce();
    expect(request.mock.calls[0][0]).toMatch(/\/admin\/tickets\/ticket-123$/);
    expect(request.mock.calls[0][1]).toEqual(
      expect.objectContaining({ method: "DELETE", credentials: "include" }),
    );
  });
});
