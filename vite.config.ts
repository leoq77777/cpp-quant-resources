import { defineConfig } from "vite";

export default defineConfig({
  // Project site: https://<user>.github.io/cpp-quant-resources/
  base: "/cpp-quant-resources/",
  server: { host: "127.0.0.1", port: 5173 },
  build: { outDir: "dist", emptyOutDir: true },
});
