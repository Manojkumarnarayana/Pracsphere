/// <reference types="vitest/config" />
declare const process: { env: Record<string, string | undefined> };
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { port: 5410, strictPort: true, proxy: { '/api': process.env.PRACFINANCE_API_URL ?? 'http://localhost:8050' } },
  // tokens.test.ts reads the stylesheets as text (`?raw`); vitest blanks CSS unless it is processed.
  test: { css: true },
});
