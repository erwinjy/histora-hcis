/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_HCIS_MOCK?: string;
  readonly VITE_HCIS_API_BASE?: string;
  readonly VITE_HCIS_MOCK_STORAGE?: "ok" | "not_initialized" | "unavailable" | string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
