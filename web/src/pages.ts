import LauncherPage from "./screens/LauncherPage.vue";
import ModsPage from "./screens/ModsPage.vue";
import OverviewPage from "./screens/OverviewPage.vue";
import ExportPage from "./screens/ExportPage.vue";
import PromptPage from "./screens/PromptPage.vue";
import SettingsPage from "./screens/SettingsPage.vue";
import type { Component } from "vue";

export const PAGES = ["launcher", "overview", "settings", "mods", "export", "prompt"] as const;
export type PageId = (typeof PAGES)[number];

const VIEWS: Record<PageId, Component> = {
  launcher: LauncherPage,
  overview: OverviewPage,
  settings: SettingsPage,
  mods: ModsPage,
  export: ExportPage,
  prompt: PromptPage,
};

export function currentPage(): PageId {
  const name = document.documentElement.dataset.page as PageId | undefined;
  return name && name in VIEWS ? name : "launcher";
}

export function viewFor(page: PageId): Component {
  return VIEWS[page];
}
