/** Requests that only read data: index, settings, examples, results and metrics. */
import { getJson, postJson } from "./client.js";

export const fetchStats = () => getJson("/api/stats");
export const fetchSettings = () => getJson("/api/settings");
export const fetchExamples = () => getJson("/api/examples");
export const fetchChunks = (params) => getJson(`/api/chunks?${params}`);
export const fetchCompare = () => getJson("/api/results/steps");
export const fetchBundles = () => getJson("/api/results/bundles");
export const fetchPaired = () => getJson("/api/results/paired");
export const fetchSummary = () => getJson("/api/results/summary");
export const fetchMetrics = (window) => getJson(`/api/ops-metrics?window=${window}`);
export const fetchBundle = (name) => getJson(`/api/results/bundles/${encodeURIComponent(name)}`);
export const fetchStackHint = (question, stack) =>
  getJson(`/api/stack-hint?q=${encodeURIComponent(question)}&stack=${encodeURIComponent(stack)}`);
export const fetchRetrieve = (question, stack) => postJson("/api/retrieve", { question, stack });
export const fetchPage = (pageId) => getJson(`/api/pages/${encodeURIComponent(pageId)}`);
