<script setup lang="ts">
import { BaseSelectableList } from "../../nativeUi";
import { computed } from "vue";

interface Card {
  id?: string;
  name: string;
  version: string;
  state: string;
  registered: boolean;
  isStar: boolean;
}

const props = defineProps<{ cards: Card[] }>();
const selected = defineModel<string>("selected", { default: "" });

const items = computed(() =>
  props.cards.map((card) => ({
    value: card.id||card.name,
    label: card.name,
    info: [card.version, card.state].filter(Boolean).join(" · "),
    description: [card.version, card.state].filter(Boolean).join(" · "),
  })),
);
</script>

<template>
  <BaseSelectableList v-model="selected" :items="items" label="versions" empty-text="—" />
</template>
