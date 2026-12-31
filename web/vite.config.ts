import { defineConfig, type Plugin } from "vite";
import vue from "@vitejs/plugin-vue";
import * as hostVue from "vue";
import { hanafubukiExtension } from "@hanafubuki/extension-sdk/vite";

// Released host imports the native ESM URL without an import map; use its
// installed shared Vue runtime, not a second copy, even in production builds.
function sharedRuntime(): Plugin {
  const names = Object.keys(hostVue).filter(k => /^[A-Za-z_$][\w$]*$/.test(k) && k !== "default");
  return {
    name: "minecraft-shared-host-runtime", enforce: "pre",
    configResolved(config) { config.build.rollupOptions.external = () => false; },
    resolveId(id) { return id === "vue" ? "\0minecraft-host:vue" : undefined; },
    load(id) {
      if (id !== "\0minecraft-host:vue") return;
      return `const mod = globalThis.__hanafubukiRuntime?.vue;\nif (!mod) throw Error("Missing Hanafubuki Vue runtime");\nexport const { ${names.join(", ")} } = mod;\nexport default mod;`;
    },
  };
}
export default defineConfig({
  plugins: [sharedRuntime(), vue(), hanafubukiExtension({ manifest: "../extension.json" }) as unknown as Plugin],
  build: { outDir: "../dist", emptyOutDir: false },
});
