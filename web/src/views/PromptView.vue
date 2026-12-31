<script setup lang="ts">
import {ref} from "vue";
import {useText} from "../i18n";
const props=defineProps<{value?:string}>();
const emit=defineEmits<{close:[string|null]}>();
const value=ref(props.value??"");
const t=useText();
</script>
<template><div class="hf-minecraft"><div class="page">
  <input v-model="value" class="input" @keyup.enter="emit('close',value)" />
  <div class="row"><button class="btn" @click="emit('close',null)">{{t('native.cancel')}}</button>
  <button class="btn btn-primary" @click="emit('close',value)">{{t('native.save')}}</button></div>
</div></div></template>
