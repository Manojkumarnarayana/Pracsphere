/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the PracLegal API as the browser sees it (default "/api", proxied to FastAPI). */
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_PRACAUTH_ORIGIN?: string;
  readonly VITE_CASE_TRACKING_API_ENABLED?: string;
  readonly VITE_COURT_CALENDAR_FILING_SOURCE_ENABLED?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
