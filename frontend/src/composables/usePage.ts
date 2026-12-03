// 页面数据加载与动作的统一处理：加载中 / 无权限（403）/ 失败提示
import { onMounted, ref } from 'vue'
import { ApiError } from '../api/client'
import { toast } from '../stores/dialog'
import { errMsg } from '../lib/errors'

export { errMsg }

/** 页面加载：load() 在挂载时执行；403 显示无权限；reload() 可重复调用 */
export function usePage(load: () => Promise<void>) {
  const loading = ref(true)
  const denied = ref(false)
  async function reload() {
    loading.value = true
    try { await load(); denied.value = false }
    catch (e) { if (e instanceof ApiError && e.status === 403) denied.value = true; else toast(errMsg(e)) }
    finally { loading.value = false }
  }
  onMounted(reload)
  return { loading, denied, reload }
}

/** 动作：成功返回结果（204 无内容时返回 true，保证成功恒为真值）；失败提示服务端原因并返回 undefined */
export async function run<T>(fn: () => Promise<T>, okMsg?: string): Promise<NonNullable<T> | true | undefined> {
  try { const r = await fn(); if (okMsg) toast(okMsg); return (r ?? true) as NonNullable<T> | true }
  catch (e) { toast(errMsg(e)); return undefined }
}
