import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Ports come from pracSI/SUITE-CONTRACTS.md section 1 (dev 5371, API 8370); override with VITE_DEV_PORT / VITE_API_TARGET in .env.local.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const port = Number(env.VITE_DEV_PORT || 5371);
  const target = env.VITE_API_TARGET || "http://127.0.0.1:8370";
  return {
    plugins: [react()],
    server: { host: "127.0.0.1", port, strictPort: true, proxy: { "/api": { target, changeOrigin: false } } },
    preview: { port, strictPort: true, proxy: { "/api": target } },
    test: { environment: "node" },
  };
});
