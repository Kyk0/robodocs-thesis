/** Settings of the unit tests. */
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],

  build: { assetsInlineLimit: 0 },
  test: {
    environment: "jsdom",
    include: ["test/unit/**/*.test.{js,jsx}"],
    restoreMocks: true,
    unstubGlobals: true,
  },
});
