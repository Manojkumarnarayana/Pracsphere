import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Ports come from PORTS.md; override with VITE_DEV_PORT / VITE_API_TARGET in .env.local.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const port = Number(env.VITE_DEV_PORT || 5331);
  const target = env.VITE_API_TARGET || "http://127.0.0.1:8330";
  return {
    plugins: [react()],
    server: { port, strictPort: true, proxy: { "/api": { target, changeOrigin: false } } },
    preview: { port, strictPort: true, proxy: { "/api": target } },
    test: { environment: "node" },
  };
});
