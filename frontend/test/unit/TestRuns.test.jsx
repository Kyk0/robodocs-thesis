/** Tests that ticking and unticking stored runs keeps the page working. */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import TestRuns from "../../src/features/results/TestRuns.jsx";

vi.mock("../../src/hooks/useAccess.jsx", () => ({ useAccess: () => ({ unauthorized() {} }) }));
vi.mock("../../src/api/index.js", () => ({
  NeedCode: class extends Error {},
  fetchBundles: async () => ({ bundles: [{ bundle: "one" }, { bundle: "two" }] }),
  fetchPaired: async () => ({ rows: [] }),
  fetchBundle: async (bundle) => ({ bundle, manifest: { sampling: {} }, tables: {} }),
}));
afterEach(cleanup);

test("runs can be ticked and unticked again", async () => {
  render(<TestRuns />);
  const one = await screen.findByRole("checkbox", { name: "Show one" });
  const two = screen.getByRole("checkbox", { name: "Show two" });
  fireEvent.click(one);
  fireEvent.click(two);
  await screen.findByRole("heading", { name: "Side by side" });
  fireEvent.click(two);
  await waitFor(() => expect(screen.queryByRole("heading", { name: "Side by side" })).toBeNull());
  fireEvent.click(one);
  expect(one.checked).toBe(false);
});
