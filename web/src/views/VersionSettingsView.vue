<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import {
  BaseInput,
  BaseSwitch,
  BaseTextarea,
  FormField,
  FormSection,
  InfoBar,
  LoadingState,
  PathInput,
  RefreshButton,
} from "../nativeUi";
import { useClient } from "../api/client";
import { instanceId as currentInstance } from "../api/context";
import { useText } from "../i18n";
import JavaListEditor from "../components/settings/JavaListEditor.vue";

interface Answer {
  values: Record<string, unknown>;
  declared: Record<string, { kind: string; default: unknown }>;
  scope: string;
}

const { attempt } = useClient();
const t = useText();
const values = ref<Record<string, unknown>>({});
const busy = ref(false);
const error = ref("");
const instanceId = currentInstance();

async function load(): Promise<void> {
  busy.value = true;
  const answer = await attempt<Answer>("settings.get", { instanceId: instanceId.value });
  busy.value = false;
  error.value = answer.error;
  values.value = answer.value?.values ?? {};
}

async function patch(key: string, value: unknown): Promise<void> {
  const answer = await attempt<{ values: Record<string, unknown> }>("settings.patch", {
    instanceId: instanceId.value,
    patch: { [key]: value },
  });
  error.value = answer.error;
  if (answer.value) values.value = answer.value.values;
}

onMounted(load);
</script>

<template>
  <div class="page">
    <div class="row">
      <span class="grow quiet">{{ t("settings.title") }}</span>
      <RefreshButton :label="t('native.refresh')" @click="load" />
    </div>
    <InfoBar v-if="error" :open="true" severity="error" :message="error" />
    <LoadingState v-if="busy" :text="t('native.loading')" />
    <FormSection v-else :title="t('parameters.isolation')">
      <FormField :label="t('parameters.isolation')">
        <BaseSwitch
          :model-value="Boolean(values.VersionArgumentIndieV2)"
          @update:model-value="(next: boolean) => patch('VersionArgumentIndieV2', next)"
        />
      </FormField>
      <FormField :label="t('parameters.isolationHelp')">
        <span class="quiet">{{ t("parameters.isolationHelp") }}</span>
      </FormField>
      <FormField :label="t('parameters.javaRange')">
        <BaseInput
          :model-value="String(values.VersionArgumentJavaRange ?? '')"
          @update:model-value="(next: string | number | null) => patch('VersionArgumentJavaRange', String(next ?? ''))"
        />
      </FormField>
      <FormField :label="t('parameters.javaPath')">
        <PathInput
          :model-value="String(values.VersionArgumentJavaSelect ?? '')"
          kind="file"
          browse-label="…"
          @update:model-value="(next: string | null) => patch('VersionArgumentJavaSelect', next ?? '')"
        />
      </FormField>
      <FormField :label="t('settings.title')">
        <BaseTextarea
          :model-value="String(values.VersionAdvanceJvm ?? '')"
          @update:model-value="(next: string) => patch('VersionAdvanceJvm', next)"
        />
      </FormField>
    </FormSection>
    <JavaListEditor v-if="!busy" />
  </div>
</template>
