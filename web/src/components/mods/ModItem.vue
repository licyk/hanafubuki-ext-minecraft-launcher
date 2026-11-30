<script setup lang="ts">
import { StatusBadge } from "@hanafubuki/extension-sdk/ui";

interface Mod {
  name: string;
  path: string;
  enabled: boolean;
  size: number;
  title: string;
  online?: { platform: string; projectId: string } | null;
}

defineProps<{ mod: Mod }>();
defineEmits<{ toggle: [] }>();
</script>

<template>
  <div class="card-row">
    <div class="card-row__text">
      <span class="card-row__title" :style="mod.enabled ? undefined : 'text-decoration: line-through'">
        {{ mod.title }}
      </span>
      <span class="card-row__description">
        {{ mod.name }}<template v-if="mod.online"> · {{ mod.online.platform }}</template>
      </span>
    </div>
    <div class="card-row__control">
      <StatusBadge :label="mod.enabled ? 'on' : 'off'" />
      <button class="btn btn-sm btn-subtle" @click="$emit('toggle')">t</button>
    </div>
  </div>
</template>
