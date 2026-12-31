<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { BaseSwitch, InfoBar, PathInput, RefreshButton, StatusBadge } from "../nativeUi";
import { useClient } from "../api/client";
import { instanceId as currentInstance } from "../api/context";
import { useText } from "../i18n";

interface ExportAnswer {
  path: string;
  index: { name: string; versionId: string; dependencies: Record<string, string> };
}

const { attempt } = useClient();
const t = useText();
const instanceId = currentInstance();
const target = ref("");
const includeAssets = ref(false);
const busy = ref(false);
const error = ref("");
const answer = ref<ExportAnswer | null>(null);

const dependencies = computed(() =>
  Object.entries(answer.value?.index.dependencies ?? {}).map(([key, value]) => ({ key, value })),
);

async function run(): Promise<void> {
  if (!instanceId.value) return;
  busy.value = true;
  const result = await attempt<ExportAnswer>("modpack.export", {
    instanceId: instanceId.value,
    path: target.value,
    includeAssets: includeAssets.value,
  });
  busy.value = false;
  error.value = result.error;
  answer.value = result.value;
}

onMounted(() => {
  target.value = "";
});
</script>

<template>
  <div class="page">
    <div class="row">
      <span class="grow quiet">{{ instanceId }}</span>
      <RefreshButton :label="t('panel.ready')" @click="run" />
    </div>
    <InfoBar v-if="error" :open="true" severity="error" :message="error" />
    <InfoBar :open="true" severity="info" :message="t('notices.exportHint')" />
    <div class="row">
      <PathInput v-model="target" kind="file" browse-label="…" class="grow" />
      <button class="btn btn-primary" :disabled="busy" @click="run">
        {{ t("notices.modpackExported", { path: "" }) }}
      </button>
    </div>
    <label class="row">
      <BaseSwitch v-model="includeAssets" />
      <span class="quiet">{{ t("steps.versionJson") }}</span>
    </label>
    <div v-if="answer" class="card-list surface-card">
      <div class="row">
        <StatusBadge :label="answer.index.name" />
        <span class="quiet">{{ answer.path }}</span>
      </div>
      <div v-for="entry in dependencies" :key="entry.key" class="row">
        <span class="quiet">{{ entry.key }}</span>
        <span class="grow">{{ entry.value }}</span>
      </div>
    </div>
  </div>
</template>
