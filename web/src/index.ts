import { defineExtension, type Disposable } from "@hanafubuki/extension-sdk";
import { computed, defineComponent, h, provide, type Component } from "vue";
import { bindApi } from "./api/client";
import { scopeKey } from "./api/context";
import { startState, stopState } from "./api/state";
import { syncLocale } from "./i18n";
import en from "../../locales/en.json";
import zh from "../../locales/zh.json";
import LauncherView from "./views/LauncherView.vue";
import OverviewView from "./views/OverviewView.vue";
import VersionSettingsView from "./views/VersionSettingsView.vue";
import ModsView from "./views/ModsView.vue";
import ExportView from "./views/ExportView.vue";
import GlobalSettings from "./views/GlobalSettings.vue";
import HomeStatus from "./views/HomeStatus.vue";
import "./style.css";
export const TYPE="io.github.licyk.minecraft-launcher:minecraft";
function wrap(component:Component) {
 return defineComponent({inheritAttrs:false,props:{instanceId:String},setup(props){
   provide(scopeKey,computed(()=>props.instanceId??""));
   return ()=>h("div",{class:"hf-minecraft"},[h(component,{key:props.instanceId??"global"})]);
 }});
}
export default defineExtension({activate(api){
 bindApi(api);
 const runtime=globalThis as unknown as {__hanafubukiRuntime?:{lucide?:Record<string,Component>}};
 const icon=runtime.__hanafubukiRuntime?.lucide?.Gamepad2;
 const views={launcher:wrap(LauncherView),overview:wrap(OverviewView),settings:wrap(VersionSettingsView),mods:wrap(ModsView),export:wrap(ExportView),global:wrap(GlobalSettings),status:wrap(HomeStatus)};
 let contributions:Disposable[]=[];
 let last="";
 function register(){
   const lang=document.documentElement.lang.startsWith("zh")?"zh":"en";
   if(last===lang)return;last=lang;syncLocale(lang);
   const t=(lang==="zh"?zh:en).native;
   contributions.forEach(item=>item.dispose());
   contributions=[
    api.contribute.page({id:"launcher",title:"Minecraft",description:t.description,home:true,titleBar:false,webuiTab:false,icon,component:views.launcher}),
    api.contribute.slot({id:"status",slot:"home:status",title:t.status,component:views.status}),
    api.contribute.slot({id:"global-settings",slot:"settings:sections",title:"Minecraft",order:10,icon,component:views.global}),
    ...(["overview","settings","mods","export"] as const).map((id,i)=>api.contribute.slot({id:"minecraft-"+id,slot:"management:sections",title:t[id],group:"minecraft",groupTitle:"Minecraft",types:[TYPE],order:10*(i+1),component:views[id]})),
   ];
 }
 register();
 const observer=new MutationObserver(register);observer.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
 api.onDispose(()=>{observer.disconnect();contributions.forEach(c=>c.dispose());stopState();bindApi(null);});
 void startState();
}});
