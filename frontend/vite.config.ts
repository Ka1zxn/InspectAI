import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const local = {
  host: "127.0.0.1",
  port: 5174,
  strictPort: true,
  proxy: { "/api/v1": "http://127.0.0.1:8002" },
};
export default defineConfig({
  plugins: [react()],
  server: { ...local, watch: { ignored: ["**/test-results/**"] } },
  preview: local,
});
