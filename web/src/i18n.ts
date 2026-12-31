import { computed, ref } from "vue";
import { launcherState } from "./api/state";

import en from "../../locales/en.json";
import zh from "../../locales/zh.json";
const hostLocale = ref("en");
export function syncLocale(value:string){hostLocale.value=value.startsWith("zh")?"zh":"en";}
export function useLocale(){return computed(()=>hostLocale.value==="zh"?"zh":"en");}
/** The backend's own strings for one dotted key, in the host's language. */
export function useText() {
  const locale = useLocale();
  const state = launcherState();
  return (key: string, values: Record<string, string | number> = {}): string => {
    const strings = {en,zh,...(state.value?.strings ?? {})};
    const table = (strings[locale.value] ?? strings.en ?? {}) as Record<string, unknown>;
    const english = (strings.en ?? {}) as Record<string, unknown>;
    const raw = lookup(table, key) || lookup(english, key) || key;
    return Object.entries(values).reduce(
      (text, [name, value]) => text.replace(`{${name}}`, String(value)),
      raw,
    );
  };
}

function lookup(table: Record<string, unknown>, key: string): string {
  let current: unknown = table;
  for (const part of key.split(".")) {
    if (typeof current !== "object" || current === null) return "";
    current = (current as Record<string, unknown>)[part];
  }
  return typeof current === "string" ? current : "";
}
