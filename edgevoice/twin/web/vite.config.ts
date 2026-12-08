import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const backend = process.env.EDGEVOICE_API ?? "http://127.0.0.1:8103";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1", port: 5103, strictPort: true, fs: { allow: ["../../.."] },
    proxy: { "/api": backend, "/ws": { target: backend.replace(/^http/, "ws"), ws: true } },
  },
  preview: {
    host: "127.0.0.1", port: 5103, strictPort: true,
    proxy: { "/api": backend, "/ws": { target: backend.replace(/^http/, "ws"), ws: true } },
  },
});
