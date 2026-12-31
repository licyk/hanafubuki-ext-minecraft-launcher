<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { BaseTabs, EmptyState, InfoBar, LoadingState, RefreshButton, StatusBadge } from "../nativeUi";
import { useClient } from "../api/client";
import { instanceId as currentInstance } from "../api/context";
import { useText } from "../i18n";
import ModItem from "../components/mods/ModItem.vue";

interface Mod {
  name: string;
  path: string;
  enabled: boolean;
  size: number;
  title: string;
  online?: { platform: string; projectId: string } | null;
}

const { attempt } = useClient();
const t = useText();
const mods = ref<Mod[]>([]);
const filter = ref("all");
const busy = ref(false);
const error = ref("");
const instanceId = currentInstance();

const tabs = computed(() => [
  { value: "all", label: `全部 (${mods.value.length})` },
  { value: "enabled", label: `启用 (${mods.value.filter((mod) => mod.enabled).length})` },
  { value: "disabled", label: `禁用 (${mods.value.filter((mod) => !mod.enabled).length})` },
]);

const shown = computed(() =>
  mods.value.filter((mod) =>
    filter.value === "all" ? true : filter.value === "enabled" ? mod.enabled : !mod.enabled,
  ),
);

async function load(): Promise<void> {
  if (!instanceId.value) return;
  busy.value = true;
  const answer = await attempt<{ mods: Mod[] }>("mods.list", { instanceId: instanceId.value });
  busy.value = false;
  error.value = answer.error;
  mods.value = answer.value?.mods ?? [];
}

async function toggle(mod: Mod): Promise<void> {
  const answer = await attempt<{ mods: Mod[] }>("mods.setEnabled", {
    instanceId: instanceId.value,
    path: mod.path,
    enabled: !mod.enabled,
  });
  error.value = answer.error;
  if (answer.value) mods.value = answer.value.mods;
}

onMounted(load);
</script>

<template>
  <div class="page">
    <div class="row">
      <StatusBadge :label="String(shown.length)" />
      <span class="grow quiet">{{ t("components.core") }}</span>
      <RefreshButton :label="t('native.refresh')" @click="load" />
    </div>
    <BaseTabs v-model="filter" :items="tabs" label="filters" selection-mode="radio" />
    <InfoBar v-if="error" :open="true" severity="error" :message="error" />
    <LoadingState v-if="busy" :text="t('native.loading')" />
    <EmptyState v-else-if="!shown.length" :title="t('notices.noMods')" :text="t('native.emptyMods')" />
    <div v-else class="card-list">
      <ModItem v-for="mod in shown" :key="mod.path" :mod="mod" @toggle="toggle(mod)" />
    </div>
  </div>
</template>
