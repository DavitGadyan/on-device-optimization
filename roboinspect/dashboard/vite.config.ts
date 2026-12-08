import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const backend = process.env.ROBOINSPECT_API ?? "http://127.0.0.1:8105";

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5105, strictPort: true, fs: { allow: ["../.."] }, proxy: { "/api": backend } },
  preview: { host: "127.0.0.1", port: 5105, strictPort: true, proxy: { "/api": backend } },
});
