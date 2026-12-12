// 云服务单例：endpoint / publishableKey / oauthRelayBaseUrl 来自 workbuddy_cloud_service 的 publicConfig。
// publishableKey 本身无权限，服务端按精确 Origin 校验；三个值可随前端发布，但不要写日志。
import { createWorkBuddyCloud } from '@tencent-ai/workbuddy-cloud-sdk'

export const cloud = createWorkBuddyCloud({
  endpoint: 'https://rental-lcm-demo.app.workbuddy.host',
  oauthRelayBaseUrl: 'https://www.workbuddy.cn/v2/as/genie-baas/oauth',
  publishableKey: 'wbpk_TPml89CHEjOJJe6mGFOxXS_Dcumgzq6R4fXcZqEk0q3rYJZfpGukVOE',
})

/** 当前云会话；无会话返回 null（未登录是正常状态，不是错误）。 */
export async function cloudSession() {
  const { data, error } = await cloud.auth.getSession()
  return error ? null : data
}
