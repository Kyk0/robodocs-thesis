/** Tests of the requests to the server and their errors. */
import { beforeEach, expect, test, vi } from "vitest";
import { fetchBundle, fetchStats, NeedCode, rateAnswer, saveCode } from "../../src/api/index.js";
import { MemoryStorage } from "./storage.js";

const reply = (status, body) =>
  new Response(typeof body === "string" ? body : JSON.stringify(body), { status });

beforeEach(() => {
  vi.stubGlobal("sessionStorage", new MemoryStorage());
});

test("every call carries the saved access code", async () => {
  const fetchMock = vi.fn(async () => reply(200, { chunks: 1 }));
  vi.stubGlobal("fetch", fetchMock);
  saveCode("s3cret");
  expect(await fetchStats()).toEqual({ chunks: 1 });
  expect(fetchMock).toHaveBeenCalledWith("/api/stats", {
    method: "GET",
    headers: { Authorization: "Bearer s3cret" },
  });
});

test("401 becomes NeedCode so the page can ask for the code", async () => {
  vi.stubGlobal("fetch", async () => reply(401, { error: "access code missing or wrong" }));
  await expect(fetchStats()).rejects.toBeInstanceOf(NeedCode);
});

test("the server's error message reaches the user", async () => {
  vi.stubGlobal("fetch", async () => reply(400, { error: "'k' must be between 1 and 20" }));
  await expect(fetchStats()).rejects.toThrow("'k' must be between 1 and 20");
});

test("an error without a JSON body names the HTTP status", async () => {
  vi.stubGlobal("fetch", async () => reply(502, "<html>bad gateway</html>"));
  await expect(fetchStats()).rejects.toThrow("HTTP 502");
});

test("a network failure is passed on, not swallowed", async () => {
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("Failed to fetch");
  });
  await expect(fetchStats()).rejects.toThrow("Failed to fetch");
});

test("a rating is sent as a JSON POST", async () => {
  const fetchMock = vi.fn(async () => reply(200, { rating: "useful" }));
  vi.stubGlobal("fetch", fetchMock);
  await rateAnswer("a1", "useful");
  const [path, options] = fetchMock.mock.calls[0];
  expect(path).toBe("/api/answers/a1/rating");
  expect(options.method).toBe("POST");
  expect(JSON.parse(options.body)).toEqual({ rating: "useful", comment: "" });
});

test("a bundle name is encoded into the path", async () => {
  const fetchMock = vi.fn(async () => reply(200, {}));
  vi.stubGlobal("fetch", fetchMock);
  await fetchBundle("a b&c=d");
  expect(fetchMock.mock.calls[0][0]).toBe("/api/results/bundles/a%20b%26c%3Dd");
});
