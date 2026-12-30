/** Browser tests with one shared access code: chat, pages, results and the security policy. */
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { ACCESS_CODE, ask, cspViolations, setLlmAwake, stackButton, WELCOME } from "./helpers.js";

const pages = (page) => page.getByRole("navigation", { name: "Pages" });
const withCode = (page) =>
  page.addInitScript((code) => sessionStorage.setItem("accessCode", code), ACCESS_CODE);

test("the access code form guards the API; a saved code loads the chat", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByLabel("Access code")).toBeVisible();
  await expect(pages(page).getByRole("link", { name: "Sources" })).toBeVisible();
  await page.getByLabel("Access code").fill("a wrong code");
  await page.getByRole("button", { name: "Use code" }).click();
  await expect(page.getByRole("alert")).toHaveText("That code was not accepted.");
  await page.getByLabel("Access code").fill(ACCESS_CODE);
  await page.getByRole("button", { name: "Use code" }).click();
  await expect(page.getByLabel("Access code")).toHaveCount(0);
  await expect(stackButton(page)).toHaveText("All documentation");
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
});

test("a streamed answer, its error state and the chat kept in this browser", async ({ page }) => {
  await withCode(page);
  await page.goto("/chat");
  const box = page.getByRole("textbox", { name: "Question" });
  await box.fill("first line");
  await box.press("Shift+Enter");
  await box.pressSequentially("second line");
  await expect(box).toHaveValue("first line\nsecond line");
  await box.fill("");

  await ask(page, "Please trigger-error now");
  await expect(page.getByText(/Something went wrong: .*time/)).toBeVisible();
  await ask(page, "How do I process one callback?");
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");
  await expect(page.getByRole("list", { name: "Sources" })).toContainText("Spinning");
  await page.getByText("Details", { exact: true }).last().click();
  const passages = page.getByTestId("passage-score");
  await expect(passages).toHaveCount(2);
  await expect(passages.first()).toContainText("score 0.970, cited");

  await expect(page).toHaveURL(/\/chat\/[\w-]+$/);
  await page.reload();
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");
  await expect(page.getByText(/Something went wrong/)).toBeVisible();
  await page.getByRole("link", { name: "New chat" }).click();
  await page.getByRole("link", { name: /^Please trigger-error now/ }).click();
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");
  await expect(page.getByText(/Something went wrong/)).toBeVisible();
});

test("an asleep model shows the banner and blocks sending until it is back", async ({
  page,
  request,
}) => {
  await withCode(page);
  await setLlmAwake(request, "code", false);
  try {
    await page.goto("/chat");
    await expect(page.getByRole("status")).toContainText("deploy/robodocs start llm");
    await page.getByRole("textbox", { name: "Question" }).fill("Anyone there?");
    await expect(page.getByRole("button", { name: "Send" })).toBeDisabled();
  } finally {
    await setLlmAwake(request, "code", true);
  }
  await page.reload();
  await expect(page.getByRole("status")).toHaveCount(0);
  await page.getByRole("textbox", { name: "Question" }).fill("Anyone there?");
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("an example question on the welcome screen is asked for its own tools", async ({ page }) => {
  await withCode(page);
  await page.goto("/chat");
  const stream = page.waitForResponse("**/api/ask/stream");
  const example = page.getByRole("list", { name: "Examples" }).getByRole("button").first();
  const tools = await example.getAttribute("title");
  expect(tools).toBeTruthy();
  await example.click();
  expect((await stream).request().postDataJSON().stack).toBe(tools);
  await expect(page.locator(".answer pre code")).toBeVisible();
});

test("Sources, Results and Operation load their data; back and forward follow the pages", async ({
  page,
}) => {
  await withCode(page);
  await page.goto("/chat");
  await pages(page).getByRole("link", { name: "Sources" }).click();
  await expect(
    page.getByRole("heading", { name: "Look it up in the documentation" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "What RoboDocs has read" })).toBeVisible();

  await pages(page).getByRole("link", { name: "Results" }).click();
  await expect(
    page.getByRole("heading", { name: "RoboDocs lifts every model we gave it to" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open the stored runs" }).click();
  await expect(page.getByRole("heading", { name: "The runs behind the settings" })).toBeVisible();
  const view = page.getByRole("group", { name: "View" });
  await view.getByRole("button", { name: "Summary" }).click();
  await expect(
    page.getByRole("heading", { name: "Documentation questions: with documentation vs without" }),
  ).toBeVisible();
  await view.getByRole("button", { name: "Test runs" }).click();
  await page.getByRole("checkbox", { name: /candidate/ }).check();
  await expect(page.getByRole("heading", { name: /^Tier B: outcomes/ })).toBeVisible();
  await page.getByRole("checkbox", { name: /baseline/ }).check();
  await expect(page.getByRole("heading", { name: "Side by side" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "b better" })).toBeVisible();
  await view.getByRole("button", { name: "Ask with and without" }).click();
  await page.getByRole("textbox", { name: "Question" }).fill("How do I process one callback?");
  await page.getByRole("button", { name: "Compare" }).click();
  await expect(
    page.getByRole("heading", { name: /Plain model \(no documentation\)/ }),
  ).toBeVisible();

  await pages(page).getByRole("link", { name: "Operation" }).click();
  await expect(page.getByRole("heading", { name: "Answers by outcome" })).toBeVisible();

  await page.goBack();
  await expect(page).toHaveURL(/\/results$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/sources$/);
  await page.goForward();
  await expect(page).toHaveURL(/\/results$/);
});

test("the stored runs list the four final runs and compare two on the same questions", async ({
  page,
}) => {
  const stored = JSON.parse(
    readFileSync("../backend/robodocs/server/results/final/site_numbers.json", "utf8"),
  ).facts;
  await page.goto("/results?tab=runs");
  await expect(page.getByText("The four final runs use the held-out questions.")).toBeVisible();
  for (const run of ["final-9b-main", "final-27b-main", "think-9b-main", "think-27b-main"])
    await expect(page.getByRole("checkbox", { name: `Show ${run}`, exact: true })).toBeVisible();
  await page.getByRole("checkbox", { name: "Show final-9b-main" }).check();
  const small = stored.models["Qwen3.5-9B"].with;
  await expect(
    page.getByRole("cell", { name: new RegExp(`\\(${small}/${stored.n}\\)`) }),
  ).toBeVisible();
  await page.getByRole("checkbox", { name: "Show final-27b-main" }).check();
  await expect(
    page.getByRole("heading", { name: "Paired differences, same questions" }),
  ).toBeVisible();
  const facts = page.getByRole("row", { name: /^Exact facts, with documentation/ });
  await expect(facts.getByRole("cell").nth(1)).toHaveText(String(stored.n));
  await expect(facts).toContainText("B lower");
  await page.getByRole("group", { name: "View" }).getByRole("button", { name: "Explore" }).click();
  await expect(
    page.getByRole("heading", { name: "Paired differences between runs" }),
  ).toBeVisible();
});

test("the landing page leads into the app; page addresses survive a reload (SPA fallback)", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("robotics docs");
  await page.getByRole("main").getByRole("link", { name: "Open the assistant" }).first().click();
  await expect(page).toHaveURL(/\/chat$/);
  await expect(page.getByLabel("Access code")).toBeVisible();

  await withCode(page);
  await page.goto("/sources");
  await expect(
    page.getByRole("heading", { name: "Look it up in the documentation" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Look it up in the documentation" }),
  ).toBeVisible();
  await page.goto("/compare");
  await expect(page).toHaveURL(/\/results\?tab=runs$/);
  await page.goto("/ops");
  await expect(page.getByRole("heading", { name: "Administration" })).toBeVisible();
  await page.goto("/no/such/page");
  await expect(page.getByRole("heading", { name: "This page does not exist" })).toBeVisible();
});

test("Stop ends an answer that is being written", async ({ page }) => {
  await withCode(page);
  await page.goto("/chat");
  await ask(page, "How do I process one callback?");
  await page.getByRole("button", { name: "Stop" }).click();
  await expect(page.getByText("Stopped. The answer above is incomplete.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Stop" })).toHaveCount(0);
});

test("no page, popover or answer breaks the Content-Security-Policy", async ({ page }) => {
  const blocked = cspViolations(page);
  await withCode(page);
  await page.goto("/");
  await page.goto("/chat");
  await stackButton(page).click();
  await expect(page.getByText("ROS 2 version")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "More options" }).click();
  await expect(page.getByLabel("My text is an error log")).toBeVisible();
  await page.keyboard.press("Escape");
  await ask(page, "How do I process one callback?");
  await expect(page.locator(".answer pre code")).toBeVisible();
  for (const path of ["/sources", "/results", "/contact", "/ops"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  }
  expect(blocked).toEqual([]);
});
