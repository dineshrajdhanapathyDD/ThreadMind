/// <reference types="vitest" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// dev:     npm run dev      -> :5173, /api proxied to the local API on :8000
// preview: npm run preview  -> :4173, serves the production build; /api proxied to PREVIEW_API (default :8001,
//          the API started in public demo mode) so production builds can be checked locally without CORS.
// production (Amplify): VITE_API_BASE is the API Gateway URL; no proxy is involved.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
  preview: { port: 4173, strictPort: true, proxy: { "/api": process.env.PREVIEW_API ?? "http://127.0.0.1:8001" } },
  build: { sourcemap: false },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
});
