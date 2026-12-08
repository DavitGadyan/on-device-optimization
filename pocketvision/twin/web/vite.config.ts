import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const backend = process.env.TWIN_BACKEND ?? "http://127.0.0.1:8101";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5101,
    strictPort: true,
    fs: { allow: ["../../.."] },
    proxy: {
      "/api": backend,
      "/ws": { target: backend.replace(/^http/, "ws"), ws: true },
    },
  },
});
