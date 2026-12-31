<script setup lang="ts">
import {ref,onMounted} from "vue";
import {useClient} from "../api/client";
import {useText} from "../i18n";
import JavaListEditor from "../components/settings/JavaListEditor.vue";
const {attempt}=useClient(),t=useText();
const clientId=ref(""),key=ref(""),proxy=ref(""),message=ref("");
onMounted(async()=>{ const result=await attempt<{values:Record<string,unknown>}>("settings.get");clientId.value=String(result.value?.values.MicrosoftClientId??"");message.value=result.error;});
async function save(){
 const patch:Record<string,unknown>={MicrosoftClientId:clientId.value};
 if(key.value)patch.CurseForgeKey=key.value;
 if(proxy.value)patch.Proxy=proxy.value;
 const result=await attempt("settings.patch",{patch});
 message.value=result.error || t("native.saved");if(!result.error){key.value="";proxy.value="";}
}
</script>
<template><div class="page">
 <h2 :title="t('native.settingsHelp')">{{t('settings.title')}}</h2>
 <p class="quiet">{{t('native.settingsHelp')}}</p>
 <label>{{t('native.clientId')}} <input v-model="clientId" class="input" /></label>
 <label>{{t('native.cfKey')}} <input v-model="key" class="input" type="password" autocomplete="off" /></label>
 <label>{{t('native.proxy')}} <input v-model="proxy" class="input" type="password" autocomplete="off" /></label>
 <div class="row"><button class="btn btn-primary" @click="save">{{t('native.save')}}</button></div>
 <p v-if="message">{{message}}</p>
 <JavaListEditor />
</div></template>
