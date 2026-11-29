import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { VitePWA } from "vite-plugin-pwa";

const backend = process.env.VITE_BACKEND_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["icon.svg", "recorder-worklet.js"],
      manifest: {
        name: "NotesMate",
        short_name: "NotesMate",
        description: "Every class becomes bilingual notes, voice summaries and revision, for every student and parent.",
        theme_color: "#1E2A5A",
        background_color: "#FBF7EF",
        display: "standalone",
        start_url: "/",
        icons: [
          { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
        ],
      },
      workbox: {
        navigateFallbackDenylist: [/^\/api\//, /^\/media\//],
        globPatterns: ["**/*.{js,css,html,svg,png,woff2,woff}"],
        maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
        runtimeCaching: [
          {
            // published notes stay readable offline
            urlPattern: ({ url }) => /^\/api\/(notes|students)\//.test(url.pathname),
            handler: "NetworkFirst",
            options: { cacheName: "notes", networkTimeoutSeconds: 4, expiration: { maxEntries: 80 } },
          },
          {
            urlPattern: ({ url }) => url.pathname.startsWith("/media/tts/"),
            handler: "CacheFirst",
            options: { cacheName: "tts", expiration: { maxEntries: 200 } },
          },
        ],
      },
    }),
  ],
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/media": { target: backend, changeOrigin: true },
      "/healthz": { target: backend, changeOrigin: true },
    },
  },
  preview: {
    port: 4173,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/media": { target: backend, changeOrigin: true },
    },
  },
  build: { chunkSizeWarningLimit: 1500 },
});
