import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Ports come from PORTS.md; override with VITE_DEV_PORT / VITE_API_TARGET in .env.local.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const port = Number(env.VITE_DEV_PORT || 5311);
  const target = env.VITE_API_TARGET || "http://127.0.0.1:8310";
  return {
    plugins: [react()],
    // Libraries change far less often than the app: keep them in their own files so a deploy of PracCrew only
    // re-downloads the app code; the libraries stay in the browser cache (nginx marks /assets/ immutable).
    // Two library files only (antd, everything else), so no chunk imports one that imports it back.
    build: {
      rollupOptions: {
        output: {
          manualChunks(id: string) {
            if (!id.includes("node_modules")) return undefined;
            if (/[\\/]node_modules[\\/](@ant-design|antd|rc-[^\\/]+|@rc-component)[\\/]/.test(id)) return "antd";
            return "vendor";
          },
        },
      },
    },
    server: { port, strictPort: true, proxy: { "/api": { target, changeOrigin: false } } },
    preview: { port, strictPort: true, proxy: { "/api": target } },
    test: { environment: "node" },
  };
});
