import { readonly, shallowRef } from "vue";
import { call, backendRequest } from "./client";

export interface LauncherStrings {
  [locale: string]: Record<string, unknown>;
}

export interface LauncherState {
  platform: string;
  locale: string;
  instancesDir: string;
  strings: LauncherStrings;
  settings: { global: Record<string, unknown>; instance?: Record<string, unknown> };
  folders: { list: Array<{ name: string; path: string }>; selected: string };
  launch: { running: boolean; instanceId: string; stage: string; logTail: string[] } | null;
  downloads: { jobs: Array<Record<string, unknown>>; speed: number; active: boolean };
  instance?: Record<string, unknown> | null;
}

const state = shallowRef<LauncherState | null>(null);
let controller: AbortController | null = null;
let pending: Promise<void> | null = null;
export function launcherState() {return readonly(state);}
export async function refresh(): Promise<void> {
  if (pending) return pending;
  pending = call<LauncherState>("state").then(v=>{state.value=v;}).catch(()=>{}).finally(()=>{pending=null;});
  return pending;
}
export async function startState(): Promise<void> {
  if (controller) return refresh();
  const current=controller=new AbortController();
  void (async () => {
    while (!current.signal.aborted) {
      try {
        const response=await backendRequest("/stream",{signal:current.signal});
        if (!response.ok || !response.body) throw Error("Stream unavailable");
        const reader=response.body.getReader(), decoder=new TextDecoder();
        let data="";
        while (!current.signal.aborted) {
          const chunk=await reader.read();
          if (chunk.done) break;
          data+=decoder.decode(chunk.value,{stream:true});
          let i: number;
          while ((i=data.indexOf("\n\n"))>=0) {
            const message=data.slice(0,i);
            data=data.slice(i+2);
            if(message.startsWith("data: ")) void refresh();
          }
          if(data.length>1000000) throw Error("Unexpected stream");
        }
      } catch { /* reconnect to the same validated loopback origin */ }
      if (!current.signal.aborted) await new Promise(resolve=>setTimeout(resolve,1500));
    }
  })();
  await refresh();
}
export function stopState(){controller?.abort();controller=null;state.value=null;}
