<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { EmptyState, InfoBar, LoadingState, RefreshButton } from "@hanafubuki/extension-sdk/ui";
import { attempt } from "../api/client";
import { launcherState, refresh, startState } from "../api/state";
import { useText } from "../i18n";
import VersionCardList from "../components/instance/VersionCardList.vue";
import AccountPicker from "../components/launch/AccountPicker.vue";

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

onMounted(async () => {
  await startState();
  await load();
});
</script>

<template>
  <div class="page">
    <div class="row">
      <span class="grow quiet">{{ folder || t("panel.noFolder") }}</span>
      <RefreshButton :label="t('panel.ready')" @click="load" />
      <button class="btn btn-primary" :disabled="running" @click="launch">
        {{ t("panel.start") }}
      </button>
    </div>
    <InfoBar v-if="message" :open="true" :severity="failed ? 'error' : 'info'" :message="message" />
    <AccountPicker />
    <LoadingState v-if="busy" :text="t('panel.ready')" />
    <EmptyState
      v-else-if="!cards.length"
      :title="t('panel.noFolder')"
      :text="t('panel.noFolderHelp')"
    />
    <VersionCardList v-else :cards="cards" />
  </div>
</template>
