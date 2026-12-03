import { computed, ref, watch, type Ref } from 'vue'

/** 客户端分页：items 变化时回到第 1 页 */
export function usePager<T>(items: Ref<T[]>, size = 15) {
  const page = ref(1)
  const pages = computed(() => Math.max(1, Math.ceil(items.value.length / size)))
  const slice = computed(() => items.value.slice((page.value - 1) * size, page.value * size))
  watch(items, () => (page.value = 1))
  watch(pages, (p) => { if (page.value > p) page.value = p })
  return { page, pages, slice, total: computed(() => items.value.length) }
}
