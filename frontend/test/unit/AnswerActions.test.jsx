/** Tests of the buttons under an answer. */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { TooltipProvider } from "../../src/components/ui/Tooltip.jsx";
import AnswerActions from "../../src/features/chat/AnswerActions.jsx";
import { MemoryStorage } from "./storage.js";

vi.mock("../../src/hooks/useAccess.jsx", () => ({ useAccess: () => ({ unauthorized: () => {} }) }));

beforeEach(() => {
  vi.stubGlobal("sessionStorage", new MemoryStorage());
});
afterEach(cleanup);

test("rating an answer the server no longer knows shows a note, not an error", async () => {
  vi.stubGlobal(
    "fetch",
    async () => new Response(JSON.stringify({ error: "unknown answer_id" }), { status: 404 }),
  );
  render(
    <TooltipProvider>
      <AnswerActions answer="a" answerId="old" />
    </TooltipProvider>,
  );
  fireEvent.click(screen.getByLabelText("Useful"));
  await waitFor(() => expect(screen.getByText(/cannot be rated/)).toBeTruthy());
  expect(screen.queryByLabelText("Useful")).toBeNull();
  expect(screen.queryByText(/unknown answer_id/)).toBeNull();
});
