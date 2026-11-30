<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { BaseTabs, EmptyState, InfoBar, LoadingState, RefreshButton } from "@hanafubuki/extension-sdk/ui";
import { attempt } from "../api/client";
import { launcherState, refresh, startState } from "../api/state";
import { useText } from "../i18n";
import VersionCardList from "../components/instance/VersionCardList.vue";
import AccountPicker from "../components/launch/AccountPicker.vue";
import DownloadView from "./DownloadView.vue";

interface Card {
  name: string;
  version: string;
  state: string;
  registered: boolean;
  isStar: boolean;
}

const t = useText();
const state = launcherState();
const cards = ref<Card[]>([]);
const message = ref("");
const failed = ref(false);
const busy = ref(false);
const selected = ref("");
const crash = ref<{ reason: string; logTail: string[] } | null>(null);
const section = ref("launch");
const sections = [
  { value: "launch", label: "Launch" },
  { value: "download", label: "Download" },
];

const folder = computed(() => state.value?.folders?.selected ?? "");
const running = computed(() => Boolean(state.value?.launch?.running));

async function load(): Promise<void> {
  busy.value = true;
  const answer = await attempt<{ cards: Card[] }>("versions.list", {});
  busy.value = false;
  if (answer.error) {
    failed.value = true;
    message.value = answer.error;
    return;
  }
  failed.value = false;
  cards.value = answer.value?.cards ?? [];
}

async function launch(): Promise<void> {
  const answer = await attempt("launch.start", {});
  failed.value = Boolean(answer.error);
  message.value = answer.error || t("notices.launching");
}

async function inspectCrash(): Promise<void> {
  const status = await attempt<{ running: boolean; instanceId: string; logTail: string[] }>(
    "launch.status",
    {},
  );
  if (!status.value?.instanceId) return;
  const answer = await attempt<{ reason: string; logTail: string[] }>("crash.analyze", {
    instanceId: status.value.instanceId,
    log: status.value.logTail,
  });
  if (answer.value) crash.value = answer.value;
}

onMounted(async () => {
  await startState();
  await load();
});
</script>

<template>
  <div class="page">
    <BaseTabs v-model="section" :items="sections" label="sections" selection-mode="radio" />
    <DownloadView v-if="section === 'download'" />
    <template v-else>
    <div class="row">
      <span class="grow quiet">{{ folder || t("panel.noFolder") }}</span>
      <RefreshButton :label="t('panel.ready')" @click="load" />
      <button class="btn btn-primary" :disabled="running" @click="launch">
        {{ t("panel.start") }}
      </button>
    </div>
    <InfoBar v-if="message" :open="true" :severity="failed ? 'error' : 'info'" :message="message" />
    <InfoBar
      v-if="crash?.reason"
      :open="true"
      severity="error"
      :message="crash.reason"
    />
    <AccountPicker />
    <LoadingState v-if="busy" :text="t('panel.ready')" />
    <EmptyState
      v-else-if="!cards.length"
      :title="t('panel.noFolder')"
      :text="t('panel.noFolderHelp')"
    />
    <VersionCardList v-else :cards="cards" />
    <div v-if="crash?.logTail?.length" class="card-list surface-card">
      <div class="row">
        <span class="grow quiet">{{ crash.logTail.slice(-3).join(" ") }}</span>
        <button class="btn btn-sm btn-subtle" @click="inspectCrash">↻</button>
      </div>
    </div>
    </template>
  </div>
</template>
