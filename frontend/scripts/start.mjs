/** "npm start": the sample server and the development server together. Ctrl+C stops both. */
import { spawn } from "node:child_process";

const port = process.env.MOCK_PORT ?? "8091";
const env = {
  MOCK_AUTH: "accounts",
  ...process.env,
  MOCK_PORT: port,
  RAG_BACKEND: `http://127.0.0.1:${port}`,
};
const run = (...args) => spawn(process.execPath, args, { stdio: "inherit", env });
const children = [
  run("--watch", "mock/server.mjs"),
  run("node_modules/vite/bin/vite.js", "--port", "5180", ...process.argv.slice(2)),
];
const stop = () => children.forEach((child) => child.kill());
children.forEach((child) => child.on("exit", stop));
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
