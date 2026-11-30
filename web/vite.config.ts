import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// One page per build, `--mode <page>`: each lands in `ui/<page>/`, because a
// frame may load its own directory only. The host's modules stay as imports.
const HOST_MODULES: Record<string, string> = {
  "@hanafubuki/extension-sdk/frame": "../../__hanafubuki/frame.js",
  "@hanafubuki/extension-sdk/ui": "../../__hanafubuki/ui.js",
  vue: "../../__hanafubuki/vue.js",
};

export const PAGES = ["launcher", "overview", "settings", "mods", "export", "prompt"] as const;
export type PageId = (typeof PAGES)[number];

export default defineConfig(({ mode }) => {
  const page: PageId = PAGES.find((name) => name === mode) ?? PAGES[0];
  const depth = page === "launcher" ? "../" : "../../";
  const modules: Record<string, string> = {
    "@hanafubuki/extension-sdk/frame": depth + "__hanafubuki/frame.js",
    "@hanafubuki/extension-sdk/ui": depth + "__hanafubuki/ui.js",
    vue: depth + "__hanafubuki/vue.js",
  };
  return {
    base: "./",
    plugins: [vue()],
    resolve: {
      // The host serves these; never bundle a second copy of Vue.
      dedupe: ["vue"],
    },
    optimizeDeps: {
      exclude: Object.keys(modules),
    },
    build: {
      outDir: page === "launcher" ? "../ui" : `../ui/${page}`,
      emptyOutDir: true,
      modulePreload: false,
      assetsDir: "",
      rollupOptions: {
        input: "index.html",
        external: Object.keys(modules),
        output: {
          paths: modules,
          entryFileNames: "[name].js",
          chunkFileNames: "[name].js",
          assetFileNames: "[name][extname]",
          inlineDynamicImports: true,
        },
      },
    },
    test: {
      include: ["src/**/*.test.ts"],
      environment: "node",
    },
  };
});
