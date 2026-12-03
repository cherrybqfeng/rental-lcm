// 全局弹层与提示：页面里 `await openForm(spec)` / `await confirmBox(msg)` / `toast(msg)`；DialogHost 负责渲染
import { reactive } from 'vue'
import type { Any, FormSpec } from '../lib/forms'
import { errMsg } from '../lib/errors'

export const dialog = reactive({
  form: null as null | { spec: FormSpec; resolve: (v: Any | null) => void },
  confirm: null as null | { message: string; danger: boolean; resolve: (v: boolean) => void },
  toast: '' as string,
})

export function openForm(spec: FormSpec): Promise<Any | null> {
  return new Promise((resolve) => { dialog.form = { spec, resolve } })
}

export function confirmBox(message: string, danger = false): Promise<boolean> {
  return new Promise((resolve) => { dialog.confirm = { message, danger, resolve } })
}

let timer: ReturnType<typeof setTimeout> | undefined
export function toast(message: string, ms = 3800) {
  dialog.toast = message
  clearTimeout(timer)
  timer = setTimeout(() => (dialog.toast = ''), ms)
}

/**
 * 弹层表单 + 服务端调用：调用失败时弹层保持打开并显示服务端原因，成功才关闭并提示。
 * 返回调用结果；取消返回 undefined。
 */
export async function formAction<T>(spec: FormSpec, call: (v: Any) => Promise<T>, okMsg?: string): Promise<T | undefined> {
  let result: T | undefined
  const v = await openForm({
    ...spec,
    onSubmit: async (vals) => {
      try { result = await call(vals) } catch (e) { return errMsg(e) }
    },
  })
  if (v && okMsg) toast(okMsg)
  return v ? result : undefined
}
