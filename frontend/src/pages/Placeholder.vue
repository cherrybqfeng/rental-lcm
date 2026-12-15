<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const title = computed(() => String(route.meta.title ?? '功能规划中'))
const group = computed(() => String(route.meta.group ?? ''))
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>{{ title }}</h1><div class="sub">{{ group }} · 功能规划中</div></div>
    </div>
    <div class="card" style="max-width:680px">
      <div class="empty" style="padding:52px 20px">
        <div style="font-size:15px;color:var(--ink);font-weight:600;margin-bottom:8px">{{ title }} 即将上线</div>
        <div>该模块正在规划建设中，敬请期待。</div>
      </div>
    </div>
  </div>
</template>
