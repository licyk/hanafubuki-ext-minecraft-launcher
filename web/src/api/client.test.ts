import { describe, test, expect, vi, afterEach } from "vitest";
import { bindApi, backendRequest, call } from "./client";
import type { ExtensionApi } from "@hanafubuki/extension-sdk";
function api(url: string, token: string | null = "token") {
 return {backend:{url},meta:{host:{bridgeToken:token}}} as unknown as ExtensionApi;
}
afterEach(()=>{bindApi(null);vi.unstubAllGlobals();});
describe("native HTTP transport",()=>{
 test("uses authenticated exact loopback and scope",async()=>{
 bindApi(api("http://127.0.0.1:5000/"));
 const fetch=vi.fn(async()=>new Response(JSON.stringify({result:{ok:true}})));
 vi.stubGlobal("fetch",fetch);
 expect(await call("state",{},"instance-1")).toEqual({ok:true});
 const [url,init]=fetch.mock.calls[0] as unknown as [string,RequestInit];
 expect(url).toBe("http://127.0.0.1:5000/rpc");
 expect(init.redirect).toBe("error");
 expect(init.headers).toEqual({Authorization:"Bearer token","Content-Type":"application/json"});
 expect(JSON.parse(init.body as string).payload.context.instanceId).toBe("instance-1");
 });
 test.each(["https://127.0.0.1:5000/","http://localhost:5000/","http://example.test/","http://127.0.0.1:5000/path","http://user@127.0.0.1:5000/"] )("rejects unsafe backend URL %s",url=>{
 bindApi(api(url));const fetch=vi.fn();vi.stubGlobal("fetch",fetch);
 expect(()=>backendRequest("/stream")).toThrow();expect(fetch).not.toHaveBeenCalled();
 });
 test("fails closed without token",()=>{
 bindApi(api("http://127.0.0.1:5000/",null));expect(()=>backendRequest("/stream")).toThrow();
 });
});
