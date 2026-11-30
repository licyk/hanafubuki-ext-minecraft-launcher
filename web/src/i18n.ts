import { computed, ref } from "vue";
import * as frame from "@hanafubuki/extension-sdk/frame";
import { launcherState } from "./api/state";

const hostLocale = ref<string | null>(frame.locale());
frame.onLocale((value) => {
  hostLocale.value = value;
});

export function useLocale() {
  return computed(() => {
    const chosen = hostLocale.value ?? "en";
    return chosen === "zh" || chosen === "en" ? chosen : "en";
  });
}

/** The backend's own strings for one dotted key, in the host's language. */
export function useText() {
  const locale = useLocale();
  const state = launcherState();
  return (key: string, values: Record<string, string | number> = {}): string => {
    const strings = state.value?.strings ?? {};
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
