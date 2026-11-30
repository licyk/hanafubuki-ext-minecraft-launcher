<script setup lang="ts">
import { onMounted, ref } from "vue";
import { BaseDialog, BaseInput } from "@hanafubuki/extension-sdk/ui";
import { frame } from "../api/client";
import { useText } from "../i18n";

const t = useText();
const open = ref(true);
const value = ref("");
const title = ref("");

onMounted(() => {
  title.value = new URLSearchParams(location.search).get("title") ?? "";
});

function accept(): void {
  open.value = false;
  frame.closeDialog({ value: value.value });
}

function cancel(): void {
  open.value = false;
  frame.closeDialog(null);
}
</script>

<template>
  <BaseDialog :open="open" :title="title || t('settings.title')" size="compact" dismissable @dismiss="cancel">
    <BaseInput v-model="value" />
    <template #footer="{ dismiss }">
      <button class="btn" @click="cancel">Cancel</button>
      <button class="btn btn-primary" @click="accept">OK</button>
    </template>
  </BaseDialog>
</template>
