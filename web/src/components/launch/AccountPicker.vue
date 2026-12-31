<script setup lang="ts">
import { computed, ref, onBeforeUnmount } from "vue";
import { BaseDropdown, BaseInput, InfoBar } from "../../nativeUi";
import { useClient } from "../../api/client";
import { useText } from "../../i18n";

interface Account {
  name: string;
  type: string;
  uuid: string;
}

const { attempt } = useClient();
const t = useText();
const accounts = ref<Account[]>([]);
const current = ref("");
const offlineName = ref("");
const error = ref("");
const busy = ref(false);
let activeFlow="";
const deviceCode = ref<{ userCode: string; verificationUri: string } | null>(null);

const options = computed(() =>
  accounts.value.map((account) => ({
    value: account.name,
    label: account.type === "legacy" ? `${account.name} (offline)` : account.name,
  })),
);

async function load(): Promise<void> {
  const answer = await attempt<{ accounts: Account[]; current: string }>("accounts.list", {});
  error.value = answer.error;
  accounts.value = answer.value?.accounts ?? [];
  current.value = answer.value?.current ?? "";
}

async function select(name: string): Promise<void> {
  current.value = name;
  const answer = await attempt("accounts.select", { name });
  error.value = answer.error;
}

async function useOffline(): Promise<void> {
  const answer = await attempt("accounts.setOffline", { name: offlineName.value });
  error.value = answer.error;
  if (!answer.error) await load();
}

async function startMicrosoft(): Promise<void> {
  busy.value = true;
  deviceCode.value = null;
  const answer = await attempt<{ flow: string; userCode: string; verificationUri: string; interval: number }>(
    "accounts.msStart",
    {},
  );
  busy.value = false;
  if (answer.error || !answer.value) {
    error.value = answer.error;
    return;
  }
  deviceCode.value = answer.value;
  activeFlow=answer.value.flow;
  busy.value=true;
  await poll(answer.value.flow,answer.value.interval);
  busy.value=false;
}

async function poll(flow: string, interval: number): Promise<void> {
  for (let attemptIndex = 0; attemptIndex < 120; attemptIndex += 1) {
    await new Promise((resolve) => setTimeout(resolve, Math.max(1000,(interval||5)*1000)));
    if(activeFlow!==flow)return;
    const answer = await attempt<{ state: string; name?: string; error?: string }>("accounts.msPoll", {
      flow,
    });
    if (answer.error) {
      error.value = answer.error;
      return;
    }
    const state = answer.value?.state;
    if (state === "done") {
      activeFlow="";
      deviceCode.value = null;
      await load();
      return;
    }
    if (state === "failed") {
      error.value = answer.value?.error ?? "";
      activeFlow="";
      deviceCode.value = null;
      return;
    }
  }
}

async function cancel(){
  const flow=activeFlow;activeFlow="";deviceCode.value=null;busy.value=false;
  if(flow) await attempt("accounts.msCancel",{flow});
}
onBeforeUnmount(()=>void cancel());
defineExpose({ load });
load();
</script>

<template>
  <div class="page">
    <InfoBar v-if="error" :open="true" severity="error" :message="error" />
    <BaseDropdown
      :model-value="current"
      :options="options"
      :label="t('parameters.account')"
      @update:model-value="select"
    />
    <div class="row">
      <BaseInput v-model="offlineName" :placeholder="t('parameters.account')" />
      <button class="btn" :disabled="!offlineName" @click="useOffline">
        {{ t("parameters.account") }}
      </button>
      <button class="btn btn-subtle" :disabled="busy" @click="startMicrosoft">Microsoft</button>
    </div>
    <p v-if="deviceCode" class="quiet">
      {{ deviceCode.userCode }} — {{ deviceCode.verificationUri }}
    </p>
    <button v-if="deviceCode" class="btn" @click="cancel">{{t("native.cancel")}}</button>
  </div>
</template>
