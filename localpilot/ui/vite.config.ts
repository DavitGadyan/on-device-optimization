import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const backend = process.env.LOCALPILOT_API ?? "http://127.0.0.1:8104";

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5104, strictPort: true, fs: { allow: ["../.."] }, proxy: { "/api": backend } },
  preview: { host: "127.0.0.1", port: 5104, strictPort: true, proxy: { "/api": backend } },
});
