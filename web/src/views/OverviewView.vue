<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { InfoBar, LoadingState, RefreshButton, StatusBadge } from "../nativeUi";
import { useClient } from "../api/client";
import { instanceId as currentInstance } from "../api/context";
import { useText } from "../i18n";

interface Detail {
  id: string;
  name: string;
  root: string;
  core: string;
  game: string;
  java: string;
  version: string;
  state: string;
  releaseTime: string;
  registered: boolean;
  loaders: Record<string, string>;
}

const { attempt } = useClient();
const t = useText();
const detail = ref<Detail | null>(null);
const busy = ref(false);
const error = ref("");
const message = ref("");

const instanceId = currentInstance();

const rows = computed(() => {
  if (!detail.value) return [];
  return [
    { label: t("parameters.minecraftVersion"), value: detail.value.version || detail.value.name },
    { label: t("parameters.loaderType"), value: Object.keys(detail.value.loaders || {}).join(", ") || "vanilla" },
    { label: t("components.core"), value: detail.value.core||detail.value.root },
    { label: t("components.game"), value: detail.value.game },
    { label: t("components.java"), value: detail.value.java || "—" },
  ];
});

async function load(): Promise<void> {
  if (!instanceId.value) return;
  busy.value = true;
  const answer = await attempt<Detail>("instances.detail", { instanceId: instanceId.value });
  busy.value = false;
  error.value = answer.error;
  detail.value = answer.value;
}

async function manage(operation: string): Promise<void> {
  const answer = await attempt<string | { folder: string }>("instances.manage", {
    instanceId: instanceId.value,
    operation,
  });
  message.value = answer.error || (typeof answer.value === "string" ? answer.value : answer.value?.folder || "");
}

onMounted(load);
</script>

<template>
  <div class="page">
    <div class="row">
      <StatusBadge v-if="detail" :label="detail.state" />
      <span class="grow quiet">{{ detail?.name ?? "" }}</span>
      <RefreshButton :label="t('native.refresh')" @click="load" />
    </div>
    <InfoBar v-if="error" :open="true" severity="error" :message="error" />
    <LoadingState v-if="busy" :text="t('native.loading')" />
    <dl v-else-if="rows.length" class="surface-card page">
      <template v-for="row in rows" :key="row.label">
        <dt class="quiet">{{ row.label }}</dt>
        <dd>{{ row.value }}</dd>
      </template>
    </dl>
    <InfoBar v-if="message" :open="true" severity="info" :message="message" />
    <div class="row">
      <button class="btn" @click="manage('fix-files')">{{ t("native.repairFiles") }}</button>
      <button class="btn" @click="manage('export-script')">{{ t("native.exportScript") }}</button>
      <button class="btn btn-subtle" @click="manage('open-folder')">{{ t("native.gameFolder") }}</button>
    </div>
  </div>
</template>
