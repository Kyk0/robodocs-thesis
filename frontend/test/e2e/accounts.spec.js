/** Browser tests with personal accounts: sign-in, chats, sources, settings and administration. */
import { expect, test } from "@playwright/test";
import {
  ask,
  cspViolations,
  expectLoginPage,
  expectSignedIn,
  PASSWORD,
  signIn,
  stackButton,
  totp,
  WELCOME,
} from "./helpers.js";

test("sign in, stay signed in after a reload, log out", async ({ page }) => {
  await signIn(page, "alice", "not the password");
  await expect(page.getByRole("alert")).toHaveText("Wrong user name or password.");
  await signIn(page, "alice");
  await expectSignedIn(page, "alice");
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
  await page.reload();
  await expectSignedIn(page, "alice");
  await page.getByRole("button", { name: "Log out" }).click();
  await expectLoginPage(page);
  await page.reload();
  await expectLoginPage(page);
});

test("two-factor login: enrol, sign in with a code, then once with a recovery code", async ({
  page,
}) => {
  const blocked = cspViolations(page);
  await signIn(page, "carol");
  await page.getByRole("link", { name: "Account of carol" }).click();
  await expect(page).toHaveURL(/\/account$/);
  await page.getByRole("button", { name: "Set up" }).click();
  await expect(page.getByRole("img", { name: "Scan with your authenticator app" })).toBeVisible();
  const secret = (await page.getByTestId("totp-secret").textContent()).trim();
  await expect(page.getByTestId("totp-uri")).toContainText(`otpauth://totp/`);
  await expect(page.getByTestId("totp-uri")).toContainText(`secret=${secret}`);
  await page.getByLabel("Code").fill(totp(secret));
  await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.getByTestId("recovery-codes").locator("li")).toHaveCount(10);
  const codes = await page.getByTestId("recovery-codes").locator("li").allTextContents();
  await expect(page.getByText("On: signing in asks for a code.")).toBeVisible();
  expect(blocked).toEqual([]);

  await page.getByRole("button", { name: "Log out" }).click();
  await signIn(page, "carol");
  await expect(page.getByRole("heading", { name: "Two-factor code" })).toBeVisible();
  await page.getByLabel("Code").fill("000000");
  await page.getByRole("button", { name: "Verify" }).click();
  await expect(page.getByRole("alert")).toContainText("That code was not accepted");
  await page.getByLabel("Code").fill(totp(secret, 1));
  await page.getByRole("button", { name: "Verify" }).click();
  await expectSignedIn(page, "carol");

  for (const expected of ["signed in", "refused"]) {
    await page.getByRole("button", { name: "Log out" }).click();
    await signIn(page, "carol");
    await page.getByLabel("Code").fill(codes[0]);
    await page.getByRole("button", { name: "Verify" }).click();
    if (expected === "signed in") await expectSignedIn(page, "carol");
    else await expect(page.getByRole("alert")).toContainText("That code was not accepted");
  }
});

test("a question streams its answer with sources, is saved with the account, reopens and is deleted", async ({
  page,
}) => {
  await signIn(page, "bob");
  await expectSignedIn(page, "bob");
  await ask(page, "This one fails: trigger-error");
  await expect(page.getByText(/Something went wrong/)).toBeVisible();
  const failed = page.getByRole("link", { name: /^This one fails/ });
  await expect(failed).toBeVisible();
  await page.reload();
  await failed.click();
  await expect(page.getByText(/Something went wrong/)).toBeVisible();
  await page.getByRole("button", { name: /Delete chat: This one fails/ }).click();
  await expect(page.getByRole("button", { name: /^Delete chat/ })).toHaveCount(0);
  // A question sent before the new page has loaded its settings would be dropped.
  const remounted = page.waitForResponse("**/api/examples");
  await page.getByRole("link", { name: "New chat" }).click();
  await remounted;
  await expect(page).toHaveURL(/\/chat$/);
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();

  const stream = page.waitForResponse("**/api/ask/stream");
  await ask(page, "How do I process one callback?");
  const first = (await stream).request().postDataJSON();
  expect(first).toMatchObject({ question: "How do I process one callback?", rag: { rag: true } });
  expect(first).not.toHaveProperty("chat_id");
  await expect(page.locator(".answer-streaming")).toBeVisible();
  const answer = page.locator(".answer").first();
  await expect(answer.locator("pre code")).toContainText("rclpy.spin_once(node, timeout_sec=0.1)");
  await expect(page.getByRole("list", { name: "Sources" }).getByRole("button")).toHaveCount(2);

  const chat = page.getByRole("link", { name: /^How do I process one callback/ });
  await expect(chat).toBeVisible();
  await expect(page).toHaveURL(/\/chat\/\d+$/);
  await page.getByRole("link", { name: "New chat" }).click();
  await expect(page).toHaveURL(/\/chat$/);
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
  await page.reload();
  await chat.click();
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");
  await expect(page.locator(".answer a[href='#a1']")).toBeVisible();
  await expect(page.getByRole("list", { name: "Sources" })).toContainText("Spinning");

  const followUp = page.waitForResponse("**/api/ask/stream");
  await ask(page, "And with a timeout?");
  const sent = (await followUp).request().postDataJSON();
  expect(sent.chat_id).toEqual(expect.any(Number));
  expect(sent.history).toEqual([
    { question: "How do I process one callback?", answer: expect.stringContaining("spin_once") },
  ]);
  await expect(page.locator(".answer pre code")).toHaveCount(2);
  await page.reload();
  await chat.click();
  await expect(page.locator(".answer")).toHaveCount(2);
  await expect(page.getByRole("button", { name: /^Delete chat/ })).toHaveCount(1);

  await page.getByRole("button", { name: /Delete chat: How do I process one callback/ }).click();
  await expect(chat).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
  await expect(chat).toHaveCount(0);
});

test("an ended session brings back the login page, and the login returns to the page", async ({
  page,
  context,
}) => {
  await signIn(page, "dave");
  await expectSignedIn(page, "dave");
  const box = page.getByRole("textbox", { name: "Question" });
  await box.fill("Is my session still there?");
  await context.clearCookies();
  await box.press("Enter");
  await expectLoginPage(page);
  await signIn(page, "dave");
  await expectSignedIn(page, "dave");
  await context.clearCookies();
  await page.goto("/chat");
  await expect(page).toHaveURL(/\/login\?next=%2Fchat$/);
  await page.getByLabel("User name").fill("dave");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/chat$/);
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
});

test("the landing page is public and its Sign in leads to the login page", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("robotics docs");
  await page.getByRole("main").getByRole("link", { name: "Sign in" }).first().click();
  await expectLoginPage(page);
});

test("password change: the current password is checked, the new one works", async ({ page }) => {
  const newPassword = "a much longer new password";
  await signIn(page, "erin");
  await page.getByRole("link", { name: "Account of erin" }).click();
  await page.getByLabel("Current password").fill("wrong current password");
  await page.getByLabel("New password").fill(newPassword);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByRole("alert")).toContainText("current password is wrong");
  await page.getByLabel("Current password").fill(PASSWORD);
  await page.getByLabel("New password").fill(newPassword);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("Password changed.")).toBeVisible();
  await page.getByRole("button", { name: "Log out" }).click();
  await signIn(page, "erin");
  await expect(page.getByRole("alert")).toHaveText("Wrong user name or password.");
  await signIn(page, "erin", newPassword);
  await expectSignedIn(page, "erin");
});

test("a citation opens its page beside the chat with the passage marked", async ({ page }) => {
  await signIn(page, "frank");
  await expectSignedIn(page, "frank");
  await ask(page, "How do I process one callback?");
  const cited = page.waitForResponse("**/api/pages/page-1");
  await page.locator(".answer a[href='#a1']").click();
  expect((await cited).status()).toBe(200);
  const panel = page.getByRole("complementary", { name: "Source" });
  await expect(panel.getByRole("heading", { name: "Spinning" })).toBeVisible();
  await expect(panel.getByText("Text before the passage.")).toBeVisible();
  await expect(panel.locator(".bg-mark-soft")).toHaveText(
    "rclpy.spin_once processes one callback.",
  );
  await expect(panel.getByRole("heading", { name: "Next section" })).toBeVisible();
  await expect(panel.getByRole("columnheader")).toHaveText(["Executor", "Threads"]);
  await expect(panel.getByRole("cell")).toHaveText(["SingleThreadedExecutor", "one"]);
  const link = panel.getByRole("link", { name: /docs\.ros\.org/ });
  await expect(link).toHaveAttribute("href", /Executors\.html/);
  const [box, answer] = [
    await panel.boundingBox(),
    await page.locator(".answer").first().boundingBox(),
  ];
  expect(box.x).toBeGreaterThan(answer.x);
  expect(box.x + box.width).toBeCloseTo(page.viewportSize().width, 0);

  await panel.getByRole("button", { name: /^Source 2: / }).click();
  await expect(panel.getByRole("heading", { name: "spin_once" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.getByRole("list", { name: "Sources" }).getByRole("button").first().click();
  await expect(panel).toBeVisible();
  await panel.getByRole("button", { name: "Close the source" }).click();
  await expect(panel).toHaveCount(0);
});

test("a rating is saved at once and can get a comment", async ({ page }) => {
  await signIn(page, "frank");
  await expectSignedIn(page, "frank");
  await ask(page, "How do I process one callback?");
  await expect(page.getByLabel("Comment on this answer")).toHaveCount(0);
  const rated = page.waitForResponse("**/api/answers/*/rating");
  await page.getByRole("button", { name: "Not useful" }).click();
  const first = await rated;
  expect(first.ok()).toBe(true);
  expect(first.request().postDataJSON()).toMatchObject({ rating: "not_useful" });
  await expect(page.getByRole("button", { name: "Not useful" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  const comment = page.getByLabel("Comment on this answer");
  await expect(comment).toHaveAttribute("placeholder", "What was wrong?");
  await expect(page.getByRole("button", { name: "Send", exact: true }).first()).toBeDisabled();
  await comment.fill("The timeout is missing.");
  const commented = page.waitForResponse("**/api/answers/*/rating");
  await comment.press("Enter");
  const second = await commented;
  expect(second.ok()).toBe(true);
  expect(second.request().postDataJSON()).toMatchObject({
    rating: "not_useful",
    comment: "The timeout is missing.",
  });
  await expect(page.getByText("Thank you.")).toBeVisible();
  await expect(comment).toHaveCount(0);
});

test("the line under a question names the searched tools and the rewritten follow-up", async ({
  page,
}) => {
  await signIn(page, "grace");
  await expectSignedIn(page, "grace");
  await ask(page, "How do I process one callback?");
  await expect(page.getByText("Searched in all documentation", { exact: true })).toBeVisible();
  await stackButton(page).click();
  await page.getByText("Jazzy", { exact: false }).first().click();
  await page.keyboard.press("Escape");
  await expect(stackButton(page)).toContainText("ROS 2 Jazzy");
  await ask(page, "And with a timeout?");
  await expect(
    page.getByText("Searched in ROS 2 Jazzy for “standalone: And with a timeout?”"),
  ).toBeVisible();
});

test("the answer settings of the account page are sent with every new question", async ({
  page,
}) => {
  await signIn(page, "grace");
  await page.getByRole("link", { name: "Account of grace" }).click();
  const passages = page.getByLabel(/^Passages per answer/);
  await expect(passages).toBeHidden();
  await page.getByText("Answer settings", { exact: true }).click();
  await expect(passages).toHaveValue("6");
  await passages.fill("3");
  await page.getByLabel(/^Temperature/).fill("0.4");
  await page.getByLabel(/^Answer length/).fill("300");

  const askedFor = async (question) => {
    await page.getByRole("link", { name: "Chat", exact: true }).click();
    const stream = page.waitForResponse("**/api/ask/stream");
    await ask(page, question);
    return (await stream).request().postDataJSON();
  };
  expect(await askedFor("With my settings?")).toMatchObject({
    rag: { rag: true, top_k: 3 },
    generation: { temperature: 0.4, max_tokens: 300 },
  });
  await page.getByRole("link", { name: "Account of grace" }).click();
  await page.getByText("Answer settings", { exact: true }).click();
  await expect(passages).toHaveValue("3");
  await page.getByRole("button", { name: "Back to defaults" }).click();
  await expect(passages).toHaveValue("6");
  const standard = await askedFor("With the defaults?");
  expect(standard.rag.top_k).toBe(6);
  expect(standard.generation).not.toHaveProperty("temperature");
});

test("an old chat shows the answer and the links of its sources, without the passages", async ({
  page,
}) => {
  await signIn(page, "henry");
  await expectSignedIn(page, "henry");
  await ask(page, "How do I process one callback?");
  await expect(page).toHaveURL(/\/chat\/\d+$/);
  await page.getByRole("link", { name: "New chat" }).click();
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
  await page.getByRole("link", { name: /^How do I process one callback/ }).click();
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");
  await expect(page.getByText("Searched in all documentation", { exact: true })).toBeVisible();
  await page.locator(".answer a[href='#a1']").click();
  const panel = page.getByRole("complementary", { name: "Source" });
  await expect(panel).toContainText("Past chats keep only the link. Open the original page.");
  await expect(panel.getByRole("link", { name: /docs\.ros\.org/ })).toHaveAttribute(
    "href",
    /Executors\.html/,
  );
  await page.keyboard.press("Escape");
  await page.getByText("Details", { exact: true }).click();
  await expect(page.getByText("not kept in past chats", { exact: true })).toBeVisible();
});

test("an administrator with a second factor sees the accounts and the operation page", async ({
  page,
}) => {
  await signIn(page, "root");
  await expectSignedIn(page, "root");
  await page.getByRole("link", { name: "Account of root" }).click();
  await page.getByRole("button", { name: "Set up" }).click();
  const secret = (await page.getByTestId("totp-secret").textContent()).trim();
  await page.getByLabel("Code").fill(totp(secret));
  await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.getByTestId("recovery-codes").locator("li")).toHaveCount(10);
  await page
    .getByRole("navigation", { name: "Pages" })
    .getByRole("link", { name: "Administration" })
    .click();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole("heading", { name: /^Users/ })).toBeVisible();
  await expect(page.getByText("alice", { exact: true }).first()).toBeVisible();
  await page
    .getByRole("navigation", { name: "Administration" })
    .getByRole("link", { name: "Operation" })
    .click();
  await expect(page).toHaveURL(/\/ops$/);
  await expect(page.getByRole("heading", { name: "Answers by outcome" })).toBeVisible();
});

test("a user sees no administration and is sent back to the chat", async ({ page }) => {
  await signIn(page, "alice");
  await expectSignedIn(page, "alice");
  await expect(page.getByRole("link", { name: "Administration" })).toHaveCount(0);
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/chat$/);
});

test("a new chat shows the same conversation after a reload and after Back", async ({ page }) => {
  await signIn(page, "grace");
  await expectSignedIn(page, "grace");
  const question = page.getByRole("heading", { name: "How do I process one callback?" });
  const followUp = page.getByRole("heading", { name: "And with a timeout?" });
  await ask(page, "How do I process one callback?");
  await expect(page).toHaveURL(/\/chat\/\d+$/);
  const address = page.url();
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");

  await page.reload();
  await expect(question).toBeVisible();
  await expect(page.locator(".answer pre code")).toContainText("rclpy.spin_once");
  await expect(page.getByRole("heading", { name: WELCOME })).toHaveCount(0);

  await ask(page, "And with a timeout?");
  await expect(followUp).toBeVisible();
  await expect(page.getByRole("button", { name: "Not useful" })).toHaveCount(2);
  await expect(page).toHaveURL(address);
  await page.reload();
  await expect(question).toBeVisible();
  await expect(followUp).toBeVisible();

  await page.getByRole("link", { name: "New chat" }).click();
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
  await ask(page, "Which executor is used?");
  await expect(page).not.toHaveURL(address);
  await expect(page).toHaveURL(/\/chat\/\d+$/);
  await page.getByRole("link", { name: "New chat" }).click();
  await expect(page.getByRole("heading", { name: WELCOME })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "Which executor is used?" })).toBeVisible();
});
