import { defineConfig, type Plugin } from "vite";
import vue from "@vitejs/plugin-vue";
import { hanafubukiExtension } from "@hanafubuki/extension-sdk/vite";

// The official SDK rewrites production host imports to the shared runtime.
export default defineConfig({
  plugins: [vue(), hanafubukiExtension({ manifest: "../extension.json" }) as unknown as Plugin],
  build: { outDir: "../dist", emptyOutDir: false },
});
