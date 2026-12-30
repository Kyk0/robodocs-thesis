/**
 * Pictures of every page with sample data, on a desktop and on a phone, into the folder OUT.
 *   MOCK_AUTH=accounts MOCK_PORT=18791 node mock/server.mjs &
 *   RAG_BACKEND=http://127.0.0.1:18791 npx vite preview --port 18792 &
 *   SITE=http://127.0.0.1:18792 node scripts/screenshots.mjs
 */
import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";

const SITE = process.env.SITE ?? "http://127.0.0.1:18792";
const OUT = process.env.OUT ?? "shots";
const VIEWS = { desktop: { width: 1440, height: 900 }, phone: { width: 390, height: 844 } };

const PAGES = {
  landing: { path: "/", signedIn: false },
  login: { path: "/login", signedIn: false },
  chat: { path: "/chat" },
  answer: { path: "/chat", ask: "How do I set a best-effort QoS profile on an rclpy subscriber?" },
  sources: { path: "/sources" },
  results: { path: "/results" },
  metrics: { path: "/ops" },
  account: { path: "/account" },
};

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();
for (const [view, viewport] of Object.entries(VIEWS)) {
  for (const scheme of ["light", "dark"]) {
    const context = await browser.newContext({
      viewport,
      colorScheme: scheme,
      reducedMotion: "reduce",
    });
    const page = await context.newPage();
    await page.goto(`${SITE}/login`);
    await page.getByLabel("User name").fill("demo");
    await page.getByLabel("Password").fill("demo");
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.waitForURL(/\/chat/);
    for (const [name, step] of Object.entries(PAGES)) {
      const target =
        step.signedIn === false
          ? await (
              await browser.newContext({ viewport, colorScheme: scheme, reducedMotion: "reduce" })
            ).newPage()
          : page;
      await target.goto(`${SITE}${step.path}`);
      await target.waitForLoadState("networkidle");
      if (step.ask) {
        const box = target.getByRole("textbox", { name: "Question" });
        await box.fill(step.ask);
        await box.press("Enter");
        await target.getByRole("button", { name: "Useful", exact: true }).waitFor();
        await target.evaluate(() => window.scrollTo(0, 0));
      }
      await target.waitForTimeout(300);
      await target.screenshot({ path: `${OUT}/${name}-${view}-${scheme}.png` });
      if (target !== page) await target.context().close();
    }
    await context.close();
  }
}
await browser.close();
