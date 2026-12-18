import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// During development the page runs on its own port and passes its requests on to the Python server.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } } },
});
