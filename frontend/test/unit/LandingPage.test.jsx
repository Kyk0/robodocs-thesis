/** Tests of the start page: links, numbers and tools. */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { TooltipProvider } from "../../src/components/ui/Tooltip.jsx";
import { KNOWLEDGE } from "../../src/lib/evaluation.js";
import { TOOLS } from "../../src/lib/tools.js";
import LandingPage from "../../src/features/landing/LandingPage.jsx";

const auth = vi.hoisted(() => ({ current: { accounts: true, user: null } }));
vi.mock("../../src/hooks/useAuth.jsx", () => ({ useAuth: () => auth.current }));

beforeEach(() => {
  vi.stubGlobal("matchMedia", () => ({
    matches: true,
    addEventListener() {},
    addListener() {},
    removeEventListener() {},
  }));
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(cleanup);

function renderLanding() {
  return render(
    <MemoryRouter>
      <TooltipProvider>
        <LandingPage />
      </TooltipProvider>
    </MemoryRouter>,
  );
}

test("the landing page states what the assistant does and leads to the sign-in in accounts mode", () => {
  auth.current = { accounts: true, user: null };
  renderLanding();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch(/robotics docs/i);
  expect(screen.getByRole("heading", { name: /robotics tools, one place to ask/ })).toBeTruthy();
  const signIn = screen.getAllByRole("link", { name: /Sign in/ });
  expect(signIn.length).toBeGreaterThan(0);
  expect(signIn.every((link) => link.getAttribute("href") === "/login")).toBe(true);
});

test("signed in, or in code mode, the way in goes straight to the chat", () => {
  auth.current = { accounts: false, user: null };
  renderLanding();
  expect(screen.queryByRole("link", { name: /Sign in/ })).toBeNull();
  expect(screen.getAllByRole("link", { name: /Open the assistant/ })[0].getAttribute("href")).toBe(
    "/chat",
  );
});

test("the numbers are the held-out results", () => {
  const { container } = renderLanding();
  const text = container.textContent;
  expect(text).toContain("1,012 questions");
  expect(screen.getByRole("img", { name: /926 of 1012/ })).toBeTruthy();
  expect(text).toContain("72RoboDocs69Claude Sonnet");
  expect(text).toContain("$0.25RoboDocs$78.70Claude Sonnet");
  expect(text).not.toContain("97.1 %");
});

test("the tool list has all tools and passages of the index", () => {
  expect(TOOLS).toHaveLength(KNOWLEDGE.tools);
  expect(TOOLS.reduce((sum, t) => sum + t.passages, 0)).toBe(KNOWLEDGE.passages);
});

test("another example can be picked on the first screen", async () => {
  renderLanding();
  fireEvent.click(screen.getByRole("button", { name: "Example about rclpy" }));
  expect(await screen.findByText("rclpy.clock.ClockHandle")).toBeTruthy();
});

test("images come from this site, and outside links open only the cited pages", () => {
  const { container } = renderLanding();
  const images = [...container.querySelectorAll("img")].map((img) => img.getAttribute("src"));
  expect(images.length).toBeGreaterThan(0);
  expect(images.every((src) => src.startsWith("/"))).toBe(true);
  const outside = [...container.querySelectorAll('a[href^="http"]')];
  expect(outside.every((a) => a.rel.includes("noopener") && a.target === "_blank")).toBe(true);
});
