/** Tests that more results belong to the search that is shown. */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import ChunkSearch from "../../src/features/sources/ChunkSearch.jsx";

const api = vi.hoisted(() => ({ fetchChunks: vi.fn(), fetchRetrieve: vi.fn() }));
vi.mock("../../src/api/index.js", () => ({ ...api, NeedCode: class extends Error {} }));
vi.mock("../../src/features/sources/SearchResult.jsx", () => ({ default: () => null }));
afterEach(cleanup);

test("Show more continues the shown search after the text was changed", async () => {
  api.fetchChunks.mockResolvedValue({ total: 5, items: [{ id: 1 }, { id: 2 }] });
  render(
    <MemoryRouter>
      <ChunkSearch stats={{}} />
    </MemoryRouter>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Find words" }));
  const field = screen.getByRole("textbox", { name: "Search the documentation" });
  fireEvent.change(field, { target: { value: "QoS" } });
  fireEvent.submit(field.closest("form"));
  const more = await screen.findByRole("button", { name: /Show more/ });
  fireEvent.change(field, { target: { value: "costmap" } });
  fireEvent.click(more);
  await waitFor(() => expect(api.fetchChunks).toHaveBeenCalledTimes(2));
  const sent = api.fetchChunks.mock.calls[1][0];
  expect([sent.get("q"), sent.get("offset")]).toEqual(["QoS", "2"]);
});
