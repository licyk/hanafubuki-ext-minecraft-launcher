import { inject, computed, type InjectionKey, type Ref } from "vue";
export const scopeKey: InjectionKey<Ref<string>> = Symbol("minecraft-instance");
export function instanceId(): Ref<string> { return inject(scopeKey, computed(() => "")); }
