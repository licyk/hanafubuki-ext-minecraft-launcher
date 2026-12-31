<script setup lang="ts">
import { onMounted, ref } from "vue";
import { EmptyState, InfoBar, PathInput, RefreshButton, StatusBadge } from "../../nativeUi";
import { useClient } from "../../api/client";
import { useText } from "../../i18n";

interface Java {
  path: string;
  folder: string;
  version: string;
  encoding: string;
}

const { attempt } = useClient();
const t = useText();
const entries = ref<Java[]>([]);
const error = ref("");
const busy = ref(false);
const manualPath = ref("");

async function load(): Promise<void> {
  const answer = await attempt<{ java: Java[] }>("java.list", {});
  error.value = answer.error;
  entries.value = answer.value?.java ?? [];
}

async function scan(): Promise<void> {
  busy.value = true;
  const answer = await attempt<{ java: Java[] }>("java.scan", {});
  busy.value = false;
  error.value = answer.error;
  if (answer.value) entries.value = answer.value.java;
}

async function add(): Promise<void> {
  if (!manualPath.value) return;
  const answer = await attempt<{ java: Java }>("java.add", { path: manualPath.value });
  error.value = answer.error;
  if (!answer.error) await load();
}

async function remove(entry: Java): Promise<void> {
  const answer = await attempt<{ java: Java[] }>("java.remove", { path: entry.path });
  error.value = answer.error;
  if (answer.value) entries.value = answer.value.java;
}

onMounted(load);
</script>

<template>
  <div class="page">
    <div class="row">
      <span class="grow quiet">{{ t("parameters.javaMode") }}</span>
      <RefreshButton :label="t('native.scanJava')" @click="scan" />
    </div>
    <InfoBar v-if="error" :open="true" severity="error" :message="error" />
    <div class="row">
      <PathInput v-model="manualPath" kind="file" browse-label="…" class="grow" />
      <button class="btn" :disabled="!manualPath" @click="add">{{ t("parameters.javaPath") }}</button>
    </div>
    <EmptyState v-if="!entries.length" :title="t('errors.noJava')" text="" />
    <div v-else class="card-list">
      <div v-for="entry in entries" :key="entry.path" class="card-row">
        <div class="card-row__text">
          <span class="card-row__title">{{ entry.version }}</span>
          <span class="card-row__description">{{ entry.path }}</span>
        </div>
        <div class="card-row__control">
          <StatusBadge :label="entry.encoding" />
          <button class="btn btn-sm btn-danger" @click="remove(entry)">×</button>
        </div>
      </div>
    </div>
  </div>
</template>
