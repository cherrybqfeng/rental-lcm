import { createRouter, createWebHashHistory, type RouterHistory } from 'vue-router'
import { token } from './api/client'
import { auth, loadMe } from './stores/auth'

export const routes = [
  { path: '/login', name: 'login', component: () => import('./pages/Login.vue'), meta: { public: true } },
  { path: '/wecom/callback', name: 'wecom-callback', component: () => import('./pages/WecomCallback.vue'), meta: { public: true } },
  { path: '/', name: 'overview', component: () => import('./pages/Overview.vue') },
  { path: '/contracts', name: 'contracts', component: () => import('./pages/Contracts.vue') },
  { path: '/contracts/new', name: 'contract-new', component: () => import('./pages/ContractWizard.vue') },
  { path: '/contracts/:no', name: 'contract-detail', component: () => import('./pages/ContractDetail.vue'), props: true },
  { path: '/imports', name: 'imports', component: () => import('./pages/Imports.vue') },
  { path: '/ledger/recon', name: 'recon', component: () => import('./pages/Reconciliation.vue') },
  { path: '/matrix', name: 'matrix', component: () => import('./pages/Matrix.vue') },
  { path: '/tenants', name: 'tenants', component: () => import('./pages/Tenants.vue') },
  { path: '/ledger', name: 'ledger', component: () => import('./pages/Ledger.vue') },
  { path: '/payables', name: 'payables', component: () => import('./pages/Payables.vue') },
  { path: '/agents', name: 'agents', component: () => import('./pages/Agents.vue') },
  { path: '/commissions', name: 'commissions', component: () => import('./pages/Commissions.vue') },
  { path: '/exits', name: 'exits', component: () => import('./pages/Exits.vue') },
  { path: '/reminders', name: 'reminders', component: () => import('./pages/Reminders.vue') },
  { path: '/admin', name: 'admin', component: () => import('./pages/Admin.vue') },
  { path: '/master-data', name: 'master-data', component: () => import('./pages/MasterData.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

/** 创建路由（含登录守卫）；测试可传入内存历史 */
export function createAppRouter(history: RouterHistory = createWebHashHistory()) {
  const router = createRouter({ history, routes })
  router.beforeEach(async (to) => {
    if (to.meta.public) {
      // 企微回调必须完成一次性令牌交换，不能被已有令牌重定向
      if (to.name === 'wecom-callback') return true
      // 已登录且无需改密 → 不停留在登录页
      if (token.get() && !auth.loaded) await loadMe()
      if (token.get() && auth.user && !auth.user.must_change_password) return { name: 'overview' }
      return true
    }
    if (!token.get()) return { name: 'login' }
    if (!auth.loaded || !auth.user) await loadMe()
    if (!auth.user) return { name: 'login' }
    if (auth.user.must_change_password) return { name: 'login' }
    return true

  })
  return router
}

export const router = createAppRouter()
