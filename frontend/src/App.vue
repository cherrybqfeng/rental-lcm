<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import DialogHost from './components/DialogHost.vue'
import { api } from './api/client'
import { auth, can, logout } from './stores/auth'
import { confirmBox } from './stores/dialog'

const route = useRoute()
const router = useRouter()
const unread = ref(0)

interface Nav { name: string; label: string; perm?: string }
const NAV: Nav[] = [
  { name: 'overview', label: '概览' }, { name: 'contracts', label: '合同', perm: 'contract.view' }, { name: 'matrix', label: '房源', perm: 'unit.view' },
  { name: 'tenants', label: '客户', perm: 'contract.view' }, { name: 'ledger', label: '应收台账', perm: 'receivable.manage' },
  { name: 'payables', label: '应付台账', perm: 'receivable.manage' },
  { name: 'agents', label: '中介', perm: 'receivable.manage' }, { name: 'commissions', label: '佣金', perm: 'receivable.manage' },
  { name: 'exits', label: '退租', perm: 'exit.manage' }, { name: 'reminders', label: '提醒', perm: 'contract.view' },
  { name: 'master-data', label: '基础数据', perm: 'master.manage' }, { name: 'admin', label: '系统管理', perm: 'user.view' },
]
const nav = computed(() => NAV.filter((n) => !n.perm || can(n.perm)))
const activeName = computed(() => (String(route.name).startsWith('contract') ? 'contracts' : route.name === 'recon' ? 'ledger' : String(route.name)))
const showShell = computed(() => route.name !== 'login' && !!auth.user)

async function refreshBadge() {
  if (!auth.user) return
  try { unread.value = (await api('/reminders?page_size=1')).unread } catch { /* 无权限或离线：不显示 */ }
}
watch(() => route.fullPath, refreshBadge)
onMounted(refreshBadge)
window.addEventListener('reminders-changed', refreshBadge)

async function doLogout() {
  if (!(await confirmBox('确认退出登录？'))) return
  await logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <RouterView v-if="!showShell" />
  <div v-else id="shell">
    <aside id="mainNav" class="side">
      <div class="logo">租赁管理系统</div>
      <RouterLink v-for="n in nav" :key="n.name" class="nav" :class="{ on: activeName === n.name }" :to="{ name: n.name }">
        <span class="ic"></span>{{ n.label }}<span v-if="n.name === 'reminders' && unread" class="bdg">{{ unread }}</span>
      </RouterLink>
      <div class="me" title="点击退出登录" @click="doLogout">
        <span class="av">{{ auth.user?.name?.slice(0, 1) }}</span>
        <span class="who">{{ auth.user?.name }} · {{ auth.user?.role || '未分配' }}</span>
      </div>
    </aside>
    <div class="content"><RouterView :key="route.fullPath" /></div>
  </div>
  <DialogHost />
</template>
