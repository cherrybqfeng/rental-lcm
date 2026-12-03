import { ApiError } from '../api/client'

/** 服务端错误转成可读提示（含逐字段原因） */
export function errMsg(e: unknown): string {
  if (e instanceof ApiError) {
    const d = Array.isArray(e.details) && e.details.length ? `：${e.details.map((x: any) => x.reason ?? x.message ?? '').filter(Boolean).join('；')}` : ''
    return e.message + d
  }
  // 客户端自行抛出的校验错误（Error）原样显示；fetch 网络失败是 TypeError，统一提示
  if (e instanceof Error && !(e instanceof TypeError) && e.message) return e.message
  return '网络错误，请稍后重试'
}
