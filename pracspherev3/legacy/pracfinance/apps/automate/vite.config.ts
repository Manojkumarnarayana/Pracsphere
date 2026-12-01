declare const process: { env: Record<string, string | undefined> };
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Decision D11: dev port 5402 (strict), preview 5422 (port plan: PORTS.md). /api is proxied to the PracFinance backend.
const target = process.env.PRACFINANCE_API_URL ?? 'http://localhost:8050';

export default defineConfig({
  plugins: [react()],
  // The test reports (Playwright traces, screenshots, uploaded fixtures) are written inside this folder while the functional tier runs against this dev server. Watched, every file Playwright wrote made Vite
  // send a full page reload to the open page (106 reloads in one run), which restarted screens in the middle of a test and stalled sign-in: the cause of the random timeouts of FT-PAM-018-01, -023-03, -025-02, -008-02 and -030-02.
  server: { port: 5402, strictPort: true, proxy: { '/api': target }, watch: { ignored: ['**/tests/reports/**'] } },
  preview: { port: 5422, strictPort: true, proxy: { '/api': target } },
});
