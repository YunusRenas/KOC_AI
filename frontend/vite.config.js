import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Geliştirmede /api istekleri FastAPI'ye yönlendirilir; kodda API adresi yazılmaz.
// Farklı bir adres gerekirse: VITE_API_PROXY=http://adres:port npm run dev
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/api": process.env.VITE_API_PROXY || "http://127.0.0.1:8000",
    },
  },
});
