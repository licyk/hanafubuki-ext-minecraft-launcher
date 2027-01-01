import * as vue from "vue";
import {strict as assert} from "node:assert";
const src=await Bun.file("../dist/index.js").text();
assert.ok(!/^\s*import\s/m.test(src),"native ESM must not have unresolved imports");
assert.ok(src.includes("__hanafubukiRuntime") && src.length<150000);
const g=globalThis as any;
const stub=vue.defineComponent({setup:()=>()=>null});
g.__hanafubukiRuntime={vue,ui:new Proxy({}, {get:()=>stub}),lucide:{Gamepad2:stub}};
g.document={documentElement:{lang:"zh"}};
g.MutationObserver=class {observe(){} disconnect(){}};
const originalFetch=globalThis.fetch;
const requests:any[]=[];
g.fetch=async (url:string, init:RequestInit)=>{
 requests.push([url,init]);
 assert.ok(url.startsWith("http://127.0.0.1:32100/"));
 assert.equal((init.headers as Record<string,string>).Authorization,"Bearer test-only-token");
 assert.equal(init.redirect,"error");
 return new Response(url.endsWith("/stream")?new ReadableStream():JSON.stringify({result:{folders:{list:[]}}}),{status:200});
};
const entry=await import(new URL("../../dist/index.js",import.meta.url).href);
const pages:any[]=[],slots:any[]=[],callbacks:any[]=[];
const api={backend:{url:"http://127.0.0.1:32100"},meta:{host:{bridgeToken:"test-only-token"}},
 contribute:{page(v:any){pages.push(v);return{dispose(){}};},slot(v:any){slots.push(v);return{dispose(){}};}},
 onDispose(fn:any){callbacks.push(fn);return{dispose(){}};}};
await entry.default.activate(api);
assert.equal(pages.length,1);assert.equal(pages[0].id,"launcher");assert.equal(pages[0].home,true);assert.equal(pages[0].webuiTab,false);
assert.equal(slots.length,6);
assert.equal(slots.filter(s=>s.slot==="management:sections").length,4);
for(const s of slots.filter(s=>s.slot==="management:sections"))assert.deepEqual(s.types,["io.github.licyk.minecraft-launcher:minecraft"]);
assert.equal(requests.length,2);
for(const fn of callbacks.reverse()) await fn();
g.fetch=originalFetch;
console.log("Native ESM contributions, shared runtime, scoped types, authenticated RPC and SSE OK");
