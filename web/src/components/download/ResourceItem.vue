<script setup lang="ts">
import { StatusBadge } from "@hanafubuki/extension-sdk/ui";

interface Entry {
  platform: string;
  id: string;
  title: string;
  description: string;
  downloads: number;
  icon: string;
}

defineProps<{ entry: Entry }>();
defineEmits<{ download: [] }>();
</script>

<template>
  <div class="card-row">
    <div class="card-row__text">
      <span class="card-row__title">{{ entry.title }}</span>
      <span class="card-row__description">{{ entry.description }}</span>
    </div>
    <div class="card-row__control">
      <StatusBadge :label="entry.platform" />
      <span class="quiet">{{ entry.downloads }}</span>
      <button class="btn btn-sm" @click="$emit('download')">↓</button>
    </div>
  </div>
</template>
