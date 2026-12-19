import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: { port: 5317 },
  // The real data JSON (about 250 KB) ships inside the bundle on purpose: no backend.
  build: { chunkSizeWarningLimit: 900 },
});
