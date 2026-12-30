/** Steps and values that the browser tests share. */
import { createHmac } from "node:crypto";
import { expect } from "@playwright/test";
import { SERVERS } from "../../playwright.config.js";

export const PASSWORD = "correct horse battery";
export const ACCESS_CODE = process.env.E2E_ACCESS_CODE;

export function totp(secret, stepOffset = 0) {
  const step = Math.floor(Date.now() / 30_000) + stepOffset;
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const hmac = createHmac("sha1", base32(secret)).update(counter).digest();
  const offset = hmac[hmac.length - 1] & 0xf;
  return String((hmac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

function base32(text) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const char of text.replace(/=+$/, "").toUpperCase())
    bits += alphabet.indexOf(char).toString(2).padStart(5, "0");
  return Buffer.from(bits.match(/.{8}/g).map((byte) => parseInt(byte, 2)));
}

export async function signIn(page, username, password = PASSWORD) {
  await page.goto("/login");
  await page.getByLabel("User name").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

export async function expectSignedIn(page, username) {
  await expect(page.getByRole("link", { name: `Account of ${username}` })).toBeVisible();
  await expect(page.getByRole("button", { name: "Log out" })).toBeVisible();
}

export const WELCOME = "What do you want to know?";

export async function expectLoginPage(page) {
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
}

export const stackButton = (page) =>
  page
    .getByRole("main")
    .getByRole("button", {
      name: /^(All documentation|ROS 2|Booster|MuJoCo|Isaac)/,
      expanded: false,
    })
    .first();

export async function ask(page, question) {
  // The question box shows the chosen tools only after the index information has loaded.
  await expect(stackButton(page)).toBeVisible();
  const box = page.getByRole("textbox", { name: "Question" });
  await box.fill(question);
  await box.press("Enter");
}

export async function setLlmAwake(request, mode, awake) {
  await request.post(`http://127.0.0.1:${SERVERS[mode].llm}/${awake ? "awake" : "asleep"}`);
}

export function cspViolations(page) {
  const found = [];
  page.on("console", (message) => {
    if (message.type() === "error" && /Content Security Policy/i.test(message.text()))
      found.push(message.text());
  });
  return found;
}
