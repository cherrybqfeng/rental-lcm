<script setup lang="ts">
// 企微授权回跳页：用一次性 httpOnly Cookie 换取令牌，令牌不经过 URL
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, token } from '../api/client'
import { applyMe } from '../stores/auth'

const router = useRouter()
const route = useRoute()
// next 由后端签名 state 校验后回传；这里只做格式兜底，不信任外部输入
const rawNext = route.query.next
const next = typeof rawNext === 'string' && rawNext.startsWith('/') && !rawNext.startsWith('//') && !rawNext.includes('\\') ? rawNext : ''
const message = ref('正在完成企业微信登录…')
const failed = ref(false)

onMounted(async () => {
  try {
    const r = await api<{ token: string }>('/auth/wecom/session', { method: 'POST' })
    // 先切路由再写入用户态：避免 App 在 auth.user 变化时重挂载本页、重复兑换
    token.set(r.token)
    message.value = '登录成功，正在进入系统…'
    if (next) await router.replace(next)
    else await router.replace({ name: 'overview' })
    applyMe(await api('/auth/me'))
  } catch (e: any) {
    failed.value = true
    message.value = e?.message || '企业微信登录失败'
  }
})
</script>

<template>
  <div class="login-wrap">
    <div class="login-card">
      <div class="form" style="text-align:center;padding:36px 24px">
        <div style="font-size:16px;font-weight:700;margin-bottom:14px">企业微信登录</div>
        <div :style="{ color: failed ? 'var(--bad)' : 'var(--muted-foreground)', fontSize: '13px' }">{{ message }}</div>
        <a v-if="failed" href="/#/login" style="display:inline-block;margin-top:18px;font-size:13px">返回登录页</a>
      </div>
    </div>
  </div>
</template>
