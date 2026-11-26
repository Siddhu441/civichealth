/// <reference types="vitest" />
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    plugins: [react()],
    build: {
      rollupOptions: {
        output: {
          manualChunks: {
            react: ["react", "react-dom", "react-router-dom"],
            charts: ["recharts"],
            forms: ["react-hook-form", "zod", "@hookform/resolvers"],
          },
        },
      },
    },
    server: {
      port: 5173,
      // Dev proxy: the browser talks only to this origin; the backend holds the data.gov.in key.
      proxy: { "/api": { target: env.VITE_DEV_PROXY_TARGET || "http://localhost:8000", changeOrigin: true } },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
    },
  };
});
