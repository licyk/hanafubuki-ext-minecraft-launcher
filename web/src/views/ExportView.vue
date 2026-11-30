<script setup lang="ts">
import { computed } from "vue";
import { InfoBar } from "@hanafubuki/extension-sdk/ui";
import { instanceId as currentInstance } from "../api/context";
import { useText } from "../i18n";

const t = useText();
const instanceId = computed(() => currentInstance());
const steps = computed(() => [
  { value: "collect", label: t("steps.versionJson") },
  { value: "write", label: t("steps.loader") },
]);
</script>

<template>
  <div class="page">
    <div class="row">
      <span class="grow quiet">{{ instanceId }}</span>
    </div>
    <InfoBar :open="true" severity="info" :message="t('notices.exportHint')" />
    <ol class="surface-card page">
      <li v-for="step in steps" :key="step.value">{{ step.label }}</li>
    </ol>
  </div>
</template>
