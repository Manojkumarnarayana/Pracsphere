import { resolve } from "node:path";
import { defineConfig } from "vite";

// AI agent mode page script (D-21): one IIFE, injected on demand by src/agent/tools.ts (not declared in the manifest).
// Appends to the pages build's outDir like vite.content.config.ts.
export default defineConfig(({ mode }) => ({
  publicDir: false,
  build: {
    outDir: mode === "devportal" ? "dist-dev" : "dist",
    emptyOutDir: false,
    sourcemap: false,
    lib: { entry: resolve(__dirname, "src/agent/agent-content.ts"), formats: ["iife"], name: "PracAgentAIContent", fileName: () => "agent-content.js" },
  },
}));
