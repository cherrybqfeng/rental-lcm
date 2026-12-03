<script setup lang="ts">
defineProps<{ page: number; pages: number; total: number; unit?: string }>()
defineEmits<{ (e: 'update:page', v: number): void }>()
</script>

<template>
  <div class="pager">
    <span>共 {{ total }} {{ unit ?? '条' }}</span>
    <span class="sp">
      <button :disabled="page <= 1" @click="$emit('update:page', page - 1)">＜</button>
      <span>{{ page }} / {{ pages }}</span>
      <button :disabled="page >= pages" @click="$emit('update:page', page + 1)">＞</button>
    </span>
  </div>
</template>
