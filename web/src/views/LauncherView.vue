<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { BaseTabs, EmptyState, InfoBar, LoadingState, RefreshButton } from "../nativeUi";
import { useClient, getApi } from "../api/client";
import { launcherState, refresh, startState } from "../api/state";
import { useText } from "../i18n";
import VersionCardList from "../components/instance/VersionCardList.vue";
import AccountPicker from "../components/launch/AccountPicker.vue";
import PromptView from "./PromptView.vue";
import DownloadView from "./DownloadView.vue";

interface Card {
  id: string;
  name: string;
  version: string;
  state: string;
  registered: boolean;
  isStar: boolean;
}

const { attempt } = useClient();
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
  { value: "launch", label: t("native.launch") },
  { value: "download", label: t("native.download") },
];

const folder = computed(() => state.value?.folders?.selected ?? "");
const activeCard = computed(()=>cards.value.find(c=>(c.id||c.name)===selected.value));
const running = computed(() => Boolean(state.value?.launch?.running));

async function load(): Promise<void> {
  busy.value = true;
  const answer = await attempt<{ cards: Card[] }>("versions.list", {refresh:true});
  busy.value = false;
  if (answer.error) {
    failed.value = true;
    message.value = answer.error;
    return;
  }
  failed.value = false;
  cards.value = answer.value?.cards ?? [];
  if(!cards.value.some(c=>(c.id||c.name)===selected.value)) selected.value=cards.value[0]?.id || cards.value[0]?.name || "";
}

async function launch(): Promise<void> {
  const card=activeCard.value;
  if(!card?.id) return;
  const answer = await attempt("launch.start", {instanceId:card.id});
  failed.value = Boolean(answer.error);
  message.value = answer.error || t("notices.launching");
}

async function folderAdd() {
  const path = await getApi().ui.pickDirectory(t("native.addFolder"));
  if(!path) return;
  const result=await attempt("folders.add",{path});
  if(!result.error) await attempt("folders.select",{path});
  message.value=result.error;failed.value=Boolean(result.error);await refresh();await load();
}
async function folderSelect(path:string) {
  const result=await attempt("folders.select",{path});
  message.value=result.error;failed.value=Boolean(result.error);await refresh();await load();
}
async function folderManual(){
  const path=await getApi().ui.openDialog<string>({title:t("native.addFolder"),component:PromptView});
  if (!path) return;
  const result=await attempt("folders.add",{path});if(!result.error)await folderSelect(path);else{message.value=result.error;failed.value=true;}
}
async function importVersion(){
  const gamePath=await getApi().ui.pickDirectory(t("native.gamePathRequired"),folder.value);
  if(!gamePath)return;
  const result=await attempt("versions.import",{name:activeCard.value?.name || "",gamePath});
  message.value=result.error;failed.value=Boolean(result.error);await load();
}
async function stop(){
  const result=await attempt("launch.stop"); message.value=result.error; failed.value=Boolean(result.error);await refresh();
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
    <DownloadView v-if="section === 'download'" :target-id="activeCard?.id || ''" />
    <template v-else>
    <div class="row">
      <select class="grow input" :value="folder" @change="folderSelect(($event.target as HTMLSelectElement).value)">
        <option value="" disabled>{{t("panel.noFolder")}}</option>
        <option v-for="item in state?.folders?.list ?? []" :key="item.path" :value="item.path">{{item.name}} ({{item.path}})</option>
      </select>
      <button class="btn" @click="folderAdd">{{t("native.addFolder")}}</button>
      <button class="btn" @click="folderManual">{{t("native.enterPath")}}</button>
      <RefreshButton :label="t('native.refresh')" @click="load" />
      <button class="btn btn-primary" :disabled="running || !activeCard?.id" @click="launch">
        {{ t("panel.start") }}
      </button>
      <button v-if="running" class="btn" @click="stop">{{t("native.stop")}}</button>
      <button v-if="activeCard && !activeCard.id" class="btn" @click="importVersion">{{t("native.import")}}</button>
    </div>
    <InfoBar v-if="message" :open="true" :severity="failed ? 'error' : 'info'" :message="message" />
    <InfoBar
      v-if="crash?.reason"
      :open="true"
      severity="error"
      :message="crash.reason"
    />
    <AccountPicker />
    <LoadingState v-if="busy" :text="t('native.loading')" />
    <EmptyState
      v-else-if="!cards.length"
      :title="t('panel.noFolder')"
      :text="t('panel.noFolderHelp')"
    />
    <VersionCardList v-else :cards="cards" v-model:selected="selected" />
    <pre v-if="state?.launch?.logTail?.length" class="output">{{state.launch.logTail.join("\n")}}</pre>
    <button class="btn" @click="inspectCrash">{{t("native.crash")}}</button>
    <div v-if="crash?.logTail?.length" class="card-list surface-card">
      <div class="row">
        <span class="grow quiet">{{ crash.logTail.slice(-3).join(" ") }}</span>
        <button class="btn btn-sm btn-subtle" @click="inspectCrash">↻</button>
      </div>
    </div>
    </template>
  </div>
</template>
