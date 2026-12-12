// WorkBuddy 账号登录：登录按钮发起，回到站点根后在应用入口分发回调。
// 该登录只用于给云存储授权（附件持久化）；业务权限仍由 Django 令牌/RBAC 决定。
import { cloud } from './cloud'

function cleanOAuthParams() {
  const url = new URL(location.href)
  let changed = false
  for (const key of ['code', 'state', 'provider']) {
    if (url.searchParams.has(key)) { url.searchParams.delete(key); changed = true }
  }
  if (changed) history.replaceState(null, '', `${url.pathname}${url.search}${url.hash}`)
}

/** 发起 WorkBuddy 登录；signInWithOAuth 不导航，需本标签页跳转。 */
export async function signInWithWorkBuddy(): Promise<string | null> {
  const back = new URL(location.href)
  back.pathname = '/'
  for (const key of ['code', 'state', 'provider']) back.searchParams.delete(key)
  const { data, error } = await cloud.auth.signInWithOAuth({ provider: 'workbuddy', redirectTo: back.toString() })
  if (error || !data?.url) return error?.message ?? '无法发起 WorkBuddy 登录'
  location.assign(data.url)
  return null
}

/**
 * 应用入口调用：有 OAuth 回调则兑换会话（必须早于路由守卫），否则仅恢复既有会话。
 * 返回 true 表示已登录（用于入口决定是否进入应用），错误以文案返回。
 */
export async function restoreCloudAuth(): Promise<{ signedIn: boolean; error?: string }> {
  const url = new URL(location.href)
  if (url.searchParams.has('code') || url.searchParams.has('error')) {
    const provider = url.searchParams.get('provider')
    if (provider !== 'workbuddy') return { signedIn: false, error: '授权回调缺少有效的登录方式' }
    const { data, error } = await cloud.auth.handleWorkBuddyCallback()
    if (error) return { signedIn: false, error: error.message }
    if (data) {
      cleanOAuthParams()
      return { signedIn: true }
    }
    return { signedIn: false }
  }
  const { data, error } = await cloud.auth.getSession()
  if (error) return { signedIn: false }
  return { signedIn: !!data }
}

export async function signOutCloud() {
  await cloud.auth.signOut()
}
