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
interface NavGroup { title?: string; items: Nav[] }
// 左侧导航：按「概览 / 招商 / 财务 / 物业 / 系统」分组。
// 用户列出的模块优先；系统已有但用户树未列出的功能合理归档到对应分组。
const NAV_GROUPS: NavGroup[] = [
  { items: [{ name: 'overview', label: '概览' }] },
  { title: '招商', items: [
    { name: 'contracts', label: '租赁合同', perm: 'contract.view' },
    { name: 'matrix', label: '房源', perm: 'unit.view' },
    { name: 'tenants', label: '客户', perm: 'contract.view' },
    { name: 'agents', label: '中介', perm: 'receivable.manage' },
    { name: 'exits', label: '退租', perm: 'exit.manage' },
  ] },
  { title: '财务', items: [
    { name: 'income-ledger', label: '收支台账' },
    { name: 'ledger', label: '应收台账', perm: 'receivable.manage' },
    { name: 'payables', label: '应付台账', perm: 'receivable.manage' },
    { name: 'invoice', label: '发票管理' },
    { name: 'commissions', label: '佣金计提', perm: 'receivable.manage' },
    { name: 'reimburse', label: '报销审批' },
    { name: 'recon', label: '对账' },
    { name: 'period-close', label: '期末转结' },
  ] },
  { title: '物业', items: [
    { name: 'supplier-contract', label: '供应商合同' },
    { name: 'utilities', label: '三水一电' },
    { name: 'parking', label: '停车系统' },
    { name: 'meeting-room', label: '会议室预订' },
    { name: 'repair', label: '报修管理' },
    { name: 'inventory', label: '库存管理' },
  ] },
  { title: '系统', items: [
    { name: 'reminders', label: '提醒中心', perm: 'contract.view' },
    { name: 'master-data', label: '基础数据', perm: 'master.manage' },
    { name: 'admin', label: '系统管理', perm: 'user.view' },
  ] },
]
// 过滤权限后丢弃空分组；保留无 perm 的占位项与概览。
const groups = computed(() => NAV_GROUPS
  .map((g) => ({ title: g.title, items: g.items.filter((n) => !n.perm || can(n.perm)) }))
  .filter((g) => g.items.length > 0))
const activeName = computed(() => (String(route.name).startsWith('contract') ? 'contracts' : String(route.name)))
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
      <div class="logo">新生丽兰园区管理系统</div>
      <div class="nav-scroll">
        <template v-for="(g, gi) in groups" :key="'g' + gi">
          <div v-if="g.title" class="nav-group">{{ g.title }}</div>
          <RouterLink v-for="n in g.items" :key="n.name" class="nav" :class="{ on: activeName === n.name, sub: !!g.title }" :to="{ name: n.name }">
            <span class="ic"></span>{{ n.label }}<span v-if="n.name === 'reminders' && unread" class="bdg">{{ unread }}</span>
          </RouterLink>
        </template>
      </div>
      <div class="me" title="点击退出登录" @click="doLogout">
        <span class="av">{{ auth.user?.name?.slice(0, 1) }}</span>
        <span class="who">{{ auth.user?.name }} · {{ auth.user?.role || '未分配' }}</span>
      </div>
    </aside>
    <div class="content"><RouterView :key="route.fullPath" /></div>
  </div>
  <DialogHost />
</template>
