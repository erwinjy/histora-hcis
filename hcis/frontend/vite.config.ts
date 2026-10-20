import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// HCIS dev server.
//  - API is same-origin and proxied to the local FastAPI backend (127.0.0.1:8765),
//    so the browser never needs backend CORS in dev.
//  - Mock mode: `VITE_HCIS_MOCK=1 npm run dev` serves bundled fixtures instead of the backend.
//  - host 127.0.0.1 + strictPort: on this machine Vite's default binding resolves to IPv6
//    ::1 only, which makes 127.0.0.1 probes fail. We bind IPv4 explicitly and verify against it.
export default defineConfig(() => ({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    // The Tauri Rust target/ dir holds thousands of multi-MB .exe files. Watching it
    // makes Vite crash with EBUSY on this machine, so it is explicitly excluded.
    watch: { ignored: ["**/src-tauri/target/**", "**/node_modules/**", "**/dist/**"] },
    proxy: {
      "/api": { target: "http://127.0.0.1:8765", changeOrigin: true },
      "/health": { target: "http://127.0.0.1:8765", changeOrigin: true },
      "/vault": { target: "http://127.0.0.1:8765", changeOrigin: true },
      // the Model Control routers are mounted at /models and /model-control, not
      // under /api, so they need their own proxy entries or the settings screen
      // 404s against the dev server while working fine against the backend.
      "/models": { target: "http://127.0.0.1:8765", changeOrigin: true },
      "/model-control": { target: "http://127.0.0.1:8765", changeOrigin: true },
    },
  },
  build: { outDir: "dist", sourcemap: true, target: "es2021" },
}));
