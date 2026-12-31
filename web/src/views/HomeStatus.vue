<script setup lang="ts">
import { launcherState } from "../api/state";
import { getApi } from "../api/client";
import { useText } from "../i18n";
const state=launcherState(),t=useText();
</script>
<template><div class="page">
  <div class="row"><span class="grow">{{state?.launch?.stage || t("panel.ready")}}</span>
  <button class="btn btn-subtle" @click="getApi().ui.openPage('launcher')">{{t("native.openLauncher")}}</button></div>
  <span class="quiet">{{state?.folders?.selected || t('panel.noFolder')}}</span>
</div></template>
