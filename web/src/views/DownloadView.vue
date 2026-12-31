<script setup lang="ts">
import { computed, ref } from "vue";
import {
  BaseDropdown,
  BaseInput,
  BaseTabs,
  EmptyState,
  InfoBar,
  LoadingState,
  StatusBadge,
} from "../nativeUi";
import { useClient } from "../api/client";
import { instanceId as currentInstance } from "../api/context";
import { useText } from "../i18n";
import ResourceItem from "../components/download/ResourceItem.vue";

interface Entry {
  platform: string;
  id: string;
  title: string;
  description: string;
  downloads: number;
  icon: string;
}

const { attempt } = useClient();
const t = useText();
const kinds = [
  { value: "mod", label: "Mod" },
  { value: "modpack", label: "Modpack" },
  { value: "resourcepack", label: "Resource pack" },
  { value: "shader", label: "Shader" },
  { value: "datapack", label: "Data pack" },
];
const kind = ref("mod");
const query = ref("");
const results = ref<Entry[]>([]);
const errors = ref<string[]>([]);
const busy = ref(false);
const page = ref(0);
const loader = ref("");
const loaders = [
  { value: "", label: "Any" },
  { value: "forge", label: "Forge" },
  { value: "neoforge", label: "NeoForge" },
  { value: "fabric", label: "Fabric" },
  { value: "quilt", label: "Quilt" },
];

const props=defineProps<{targetId?:string}>();
const injected=currentInstance();
const instanceId=computed(()=>props.targetId||injected.value);

async function run(reset = true): Promise<void> {
  busy.value = true;
  if (reset) page.value = 0;
  const answer = await attempt<{ results: Entry[]; errors: string[]; hasMore: boolean }>(
    "resources.search",
    {
      kind: kind.value,
      query: query.value,
      loader: loader.value,
      page: page.value,
    },
  );
  busy.value = false;
  errors.value = answer.value?.errors ?? (answer.error ? [answer.error] : []);
  if (answer.value) {
    results.value = reset ? answer.value.results : [...results.value, ...answer.value.results];
  }
}

async function download(entry: Entry): Promise<void> {
  if (!instanceId.value) {errors.value=[t("native.selectInstance")];return;}
  const detail = await attempt<{ files: Array<{ url: string; name: string; sha1: string; size: number }> }>(
    "resources.detail",
    { platform: entry.platform, id: entry.id },
  );
  const file = detail.value?.files?.[0];
  if (!file) {
    errors.value = [detail.error || "no file"];
    return;
  }
  const result = await attempt("resources.download", {
    instanceId: instanceId.value,
    kind: kind.value,
    url: file.url,
    name: file.name,
    sha1: file.sha1,
    size: file.size,
  });
  if(result.error) errors.value=[result.error];
}
</script>

<template>
  <div class="page">
    <div class="row">
      <BaseInput v-model="query" :placeholder="t('native.search')" class="grow" @keyup.enter="run()" />
      <BaseDropdown v-model="loader" :options="loaders" label="loader" />
      <button class="btn btn-primary" :disabled="busy" @click="run()">{{ t("panel.start") }}</button>
    </div>
    <BaseTabs v-model="kind" :items="kinds" label="kind" selection-mode="radio" @update:model-value="run()" />
    <InfoBar v-for="problem in errors" :key="problem" :open="true" severity="warning" :message="problem" />
    <LoadingState v-if="busy" :text="t('native.loading')" />
    <EmptyState v-else-if="!results.length" :title="t('notices.noMods')" text="" />
    <div v-else class="card-list">
      <ResourceItem
        v-for="entry in results"
        :key="entry.platform + entry.id"
        :entry="entry"
        @download="download(entry)"
      />
    </div>
    <div v-if="results.length" class="row">
      <button class="btn btn-subtle" @click="page += 1; run(false)">+</button>
    </div>
  </div>
</template>
