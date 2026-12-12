<script setup lang="ts">
// 登录；首次登录（服务端要求改密）时同一页切换为「修改口令」，改密成功后重新登录
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, token } from '../api/client'
import { applyMe, auth, loadMe } from '../stores/auth'
import { run } from '../composables/usePage'
import { toast } from '../stores/dialog'
import { signInWithWorkBuddy } from '../cloudAuth'

const router = useRouter()
const mode = ref<'login' | 'change'>('login')
const username = ref('')
const password = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const busy = ref(false)
const error = ref('')
// 企微登录入口仅在服务端配置完整时展示；云端演示版不展示必然失败的入口
const wecomEnabled = ref(false)

onMounted(async () => {
  try {
    const r = await api<{ enabled: boolean }>('/auth/wecom/status')
    wecomEnabled.value = !!r.enabled
  } catch { /* 探测失败时保持隐藏，避免展示不可用入口 */ }
})

if (token.get()) void loadMe().then(() => { if (auth.user?.must_change_password) mode.value = 'change' })

async function login() {
  error.value = ''
  if (!username.value.trim() || !password.value) { error.value = '请输入账号与口令'; return }
  busy.value = true
  const r = await run(() => api('/auth/login', { method: 'POST', body: { username: username.value.trim(), password: password.value } }))
  busy.value = false
  if (!r) { password.value = ''; return }
  token.set(r.token)
  if (r.user?.must_change_password) { mode.value = 'change'; auth.user = r.user; return }
  applyMe(await api('/auth/me'))
  password.value = ''
  await router.replace({ name: 'overview' })
}

async function workbuddyLogin() {
  error.value = ''
  busy.value = true
  const err = await signInWithWorkBuddy()
  busy.value = false
  if (err) error.value = err
}

async function change() {
  error.value = ''
  if (!password.value || !newPassword.value) { error.value = '请输入原口令与新口令'; return }
  if (newPassword.value !== confirmPassword.value) { error.value = '两次输入的新口令不一致'; return }
  busy.value = true
  // 改密成功返回 204（无内容），故用显式布尔判断成败；失败时 run 已提示服务端原因（如口令强度不足）
  const ok = await run(async () => { await api('/auth/password', { method: 'POST', body: { old_password: password.value, new_password: newPassword.value } }); return true })
  busy.value = false
  if (!ok) return
  token.clear()
  auth.user = null
  auth.loaded = false
  password.value = newPassword.value = confirmPassword.value = ''
  mode.value = 'login'
  toast('口令已修改，请使用新口令登录')
}
</script>

<template>
  <div class="login-wrap">
    <div class="login-card">
      <div class="hero">
        <div style="font-size:20px;font-weight:700">新生丽兰园区</div>
        <div style="font-size:14px;opacity:.85;margin-top:6px">写字楼租赁全生命周期管理系统</div>
        <ul style="font-size:12.5px;line-height:2.1;opacity:.92;padding-left:18px;margin-top:18px">
          <li>合同 — 收款 — 房间 — 客户，一条主线管到底</li>
          <li>每一笔让利可审计 · 每一笔收款可对账</li>
          <li>每一个关键日期有提醒 · 每一次特批可追溯</li>
        </ul>
        <div style="margin-top:auto;font-size:11px;opacity:.7">Rental-LCM</div>
      </div>
      <form class="form" @submit.prevent="mode === 'login' ? login() : change()">
        <div style="font-size:16px;font-weight:700;margin-bottom:4px">{{ mode === 'login' ? '账号登录' : '首次登录：请修改口令' }}</div>
        <div style="font-size:12px;color:#8a96ad;margin-bottom:20px">
          {{ mode === 'login' ? '账号由系统管理员创建；首次登录需修改口令' : '新口令至少 8 位，须含字母与数字' }}
        </div>
        <template v-if="mode === 'login'">
          <label style="font-size:12px;color:#8a96ad">账号</label>
          <input v-model="username" autocomplete="username" autofocus />
        </template>
        <label style="font-size:12px;color:#8a96ad;display:block;margin-top:14px">{{ mode === 'login' ? '口令' : '原口令' }}</label>
        <input v-model="password" type="password" :autocomplete="mode === 'login' ? 'current-password' : 'current-password'" />
        <template v-if="mode === 'change'">
          <label style="font-size:12px;color:#8a96ad;display:block;margin-top:14px">新口令</label>
          <input v-model="newPassword" type="password" autocomplete="new-password" />
          <label style="font-size:12px;color:#8a96ad;display:block;margin-top:14px">确认新口令</label>
          <input v-model="confirmPassword" type="password" autocomplete="new-password" />
        </template>
        <div style="font-size:11.5px;color:#8a96ad;margin:10px 0 16px">登录失败 5 次将锁定 15 分钟；会话 12 小时有效</div>
        <div v-if="error" style="color:var(--bad);font-size:12px;margin-bottom:8px">{{ error }}</div>
        <button class="btn btn-p" type="submit" style="width:100%;padding:9px" :disabled="busy">{{ mode === 'login' ? '登 录' : '修 改' }}</button>
        <template v-if="mode === 'login'">
          <div style="display:flex;align-items:center;gap:10px;margin:16px 0 12px;color:var(--muted-foreground);font-size:12px">
            <span style="flex:1;height:1px;background:var(--border)"></span><span>或</span><span style="flex:1;height:1px;background:var(--border)"></span>
          </div>
          <a v-if="wecomEnabled" class="btn" href="/api/v1/auth/wecom/authorize" style="display:block;width:100%;padding:9px;text-align:center;text-decoration:none">企业微信登录</a>
          <button class="btn" type="button" style="width:100%;padding:9px;margin-top:8px" :disabled="busy" @click="workbuddyLogin">使用 WorkBuddy 登录</button>
          <div style="font-size:11px;color:var(--muted-foreground);margin-top:8px;line-height:1.6">
            WorkBuddy 登录用于把合同附件保存到云端存储；业务权限仍由系统账号决定。
          </div>
        </template>
      </form>
    </div>
  </div>
</template>
