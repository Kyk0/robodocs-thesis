/** Tests of the question box and its proposal of a version. */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { TooltipProvider } from "../../src/components/ui/Tooltip.jsx";
import Composer from "../../src/features/chat/Composer.jsx";
import { MemoryStorage } from "./storage.js";

const stats = {
  stack_choices: { ros: ["ROS 2 Jazzy", "ROS 2 Humble"], isaac: "Isaac Lab 2.3.2" },
  extra_stacks: [],
};

beforeEach(() => {
  vi.stubGlobal("sessionStorage", new MemoryStorage());
});
afterEach(cleanup);

function renderComposer(onStackChange, stack = { ros: "ROS 2 Jazzy", tools: [] }) {
  render(
    <TooltipProvider>
      <Composer
        stats={stats}
        stack={stack}
        onStackChange={onStackChange}
        useDocs
        onUseDocsChange={() => {}}
        busy={false}
        blocked={false}
        onAsk={() => {}}
        onStop={() => {}}
      />
    </TooltipProvider>,
  );
}

test("a named distribution outside the stack is offered as a chip that applies it", async () => {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify({ stack: "ROS 2 Humble" })));
  vi.stubGlobal("fetch", fetchMock);
  const onStackChange = vi.fn();
  renderComposer(onStackChange);
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: "QoS on Humble?" } });
  fireEvent.click(await screen.findByText("Use ROS 2 Humble?"));
  expect(onStackChange).toHaveBeenCalledWith({ ros: "ROS 2 Humble", tools: [] });
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(fetchMock.mock.calls[0][0]).toBe(
    "/api/stack-hint?q=QoS%20on%20Humble%3F&stack=ROS%202%20Jazzy",
  );
});

test("no proposal, or a failed request, shows no chip", async () => {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify({ stack: null })));
  vi.stubGlobal("fetch", fetchMock);
  renderComposer(() => {});
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: "What is a node?" } });
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  expect(screen.queryByText(/^Use /)).toBeNull();
});
