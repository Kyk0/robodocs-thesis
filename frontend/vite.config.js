/** Build settings and the proxy of the development server to the back end. */
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const backend = process.env.RAG_BACKEND || "http://127.0.0.1:8090";
const toBackend = {
  target: backend,
  configure: (proxy) => proxy.on("proxyReq", (req) => req.removeHeader("origin")),
};

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { "/api": toBackend, "/health": toBackend },
  },
  build: {
    assetsInlineLimit: 0,
  },
});
