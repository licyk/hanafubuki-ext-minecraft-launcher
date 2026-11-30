import { readonly, shallowRef } from "vue";
import { call, frame } from "./client";

export interface LauncherStrings {
  [locale: string]: Record<string, unknown>;
}

export interface LauncherState {
  platform: string;
  locale: string;
  instancesDir: string;
  strings: LauncherStrings;
  settings: { global: Record<string, unknown>; instance?: Record<string, unknown> };
  folders: { list: Array<{ name: string; path: string }>; selected: string };
  launch: { running: boolean; instanceId: string; stage: string; logTail: string[] } | null;
  downloads: { jobs: Array<Record<string, unknown>>; speed: number; active: boolean };
  instance?: Record<string, unknown> | null;
}

const state = shallowRef<LauncherState | null>(null);
let started = false;

export function launcherState() {
  return readonly(state);
}

export async function startState(): Promise<void> {
  if (started) return;
  started = true;
  frame.onState<LauncherState>((next) => {
    state.value = next;
  });
  frame.onLocale(() => {
    void refresh();
  });
  frame.ready();
  try {
    state.value = await call<LauncherState>("state", {});
  } catch {
    state.value = null;
  }
}

export async function refresh(): Promise<void> {
  try {
    state.value = await call<LauncherState>("state", {});
  } catch {
    return;
  }
}
