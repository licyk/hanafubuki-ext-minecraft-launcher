<script setup lang="ts">
import { computed, ref } from "vue";
import { BaseDropdown, BaseInput, InfoBar } from "@hanafubuki/extension-sdk/ui";
import { attempt } from "../../api/client";
import { useText } from "../../i18n";

interface Account {
  name: string;
  type: string;
  uuid: string;
}

const t = useText();
const accounts = ref<Account[]>([]);
const current = ref("");
const offlineName = ref("");
const error = ref("");
const busy = ref(false);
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
  const answer = await attempt<{ flow: string; userCode: string; verificationUri: string }>(
    "accounts.msStart",
    {},
  );
  busy.value = false;
  if (answer.error || !answer.value) {
    error.value = answer.error;
    return;
  }
  deviceCode.value = answer.value;
  if (answer.value.verificationUri) void window.open(answer.value.verificationUri, "_blank");
  await poll(answer.value.flow);
}

async function poll(flow: string): Promise<void> {
  for (let attemptIndex = 0; attemptIndex < 120; attemptIndex += 1) {
    await new Promise((resolve) => setTimeout(resolve, 5000));
    const answer = await attempt<{ state: string; name?: string; error?: string }>("accounts.msPoll", {
      flow,
    });
    if (answer.error) {
      error.value = answer.error;
      return;
    }
    const state = answer.value?.state;
    if (state === "done") {
      deviceCode.value = null;
      await load();
      return;
    }
    if (state === "failed") {
      error.value = answer.value?.error ?? "";
      deviceCode.value = null;
      return;
    }
  }
}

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
  </div>
</template>
