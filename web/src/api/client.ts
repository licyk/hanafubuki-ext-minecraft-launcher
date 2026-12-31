import type { ExtensionApi } from "@hanafubuki/extension-sdk";
import { instanceId } from "./context";
let activeApi: ExtensionApi | null = null;
export function bindApi(api: ExtensionApi | null) { activeApi = api; }
export function getApi(): ExtensionApi { if (!activeApi) throw Error("Minecraft backend not available"); return activeApi; }
export function backendRequest(path: "/rpc" | "/stream", init: RequestInit = {}) {
  const api = getApi();
  const url = new URL(api.backend.url!);
  if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || !url.port || url.username || url.password || url.search || url.hash || url.pathname !== "/")
    throw Error("Invalid Minecraft backend origin");
  const token = api.meta.host?.bridgeToken;
  if (!token) throw Error("Minecraft backend token missing");
  return fetch(url.origin + path, { ...init, redirect: "error", cache: "no-store",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + token } });
}
export async function call<T>(method: string, params: Record<string, unknown> = {}, scope = ""): Promise<T> {
  const response = await backendRequest("/rpc", { method: "POST",
    body: JSON.stringify({method,payload:{params, context:{instanceId:scope}}}) });
  const result = await response.json();
  if (!response.ok || result.error) throw Error(typeof result.error === "string" ? result.error : "Minecraft operation failed");
  return result.result as T;
}
export async function attempt<T>(method: string, params: Record<string, unknown> = {}, scope = ""): Promise<{value:T|null;error:string}> {
  try { return {value:await call<T>(method,params,scope),error:""}; }
  catch(e) { return {value:null,error:e instanceof Error ? e.message : "Minecraft operation failed"}; }
}
export function useClient() {
  const scope=instanceId();
  return {attempt:<T>(method:string,params:Record<string,unknown>={})=>attempt<T>(method,params,scope.value)};
}
