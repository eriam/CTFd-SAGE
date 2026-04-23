import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  resolve: {
    alias:
      mode === "test"
        ? { "@sage3/sageplugin": new URL("src/__mocks__/sage3plugin.ts", import.meta.url).pathname }
        : {},
  },
  build: {
    rollupOptions: {
      external: ["@sage3/sageplugin"],
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/setupTests.ts",
  },
}));
