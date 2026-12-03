// 首次登录强制改密：登录返回 must_change_password → 同一组框改为「原口令 / 新口令」→ 调改密接口 → 回到登录。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { bindLogin } from '../bind'

const press = (el: HTMLElement, text: string) => {
  for (const ch of text) el.dispatchEvent(new KeyboardEvent('keydown', { key: ch, cancelable: true, bubbles: true }))
}

describe('首次登录改密', () => {
  beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

  it('登录 → 改密模式 → 提交改密 → 清令牌回登录', async () => {
    mount(App, { attachTo: document.body })
    bindLogin()
    const calls: { u: string; b: any; auth?: string }[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: any) => {
      calls.push({ u: url, b: init.body ? JSON.parse(init.body) : null, auth: init.headers.Authorization })
      if (url.endsWith('/auth/login')) return new Response(JSON.stringify({ token: 'tok', user: { name: '管', role: '管理员', must_change_password: true } }))
      if (url.endsWith('/auth/password')) return new Response(null, { status: 204 })
      return new Response('{}')
    }))
    const [acct, pwd] = Array.from(document.querySelectorAll<HTMLElement>('#sc-login .fld .v'))
    const btn = document.querySelector<HTMLButtonElement>('#sc-login button.btn-p')!
    acct.textContent = 'admin'
    press(pwd, 'Initial1x')
    btn.click()
    await vi.waitFor(() => expect(btn.textContent).toBe('修 改'))
    expect(document.querySelectorAll('#sc-login .fld label')[0].textContent).toBe('原口令')
    expect(sessionStorage.getItem('lcm.token')).toBe('tok')
    press(acct, 'Initial1x')
    expect(acct.textContent).toBe('•'.repeat(9))
    press(pwd, 'NewPassw0rd2')
    btn.click()
    await vi.waitFor(() => expect(btn.textContent).toBe('登 录'))
    const pw = calls.find((c) => c.u.endsWith('/auth/password'))!
    expect(pw.b).toEqual({ old_password: 'Initial1x', new_password: 'NewPassw0rd2' })
    expect(pw.auth).toBe('Bearer tok')
    expect(sessionStorage.getItem('lcm.token')).toBeNull()
    expect(document.querySelectorAll('#sc-login .fld label')[0].textContent).toBe('账号')
    expect(acct.textContent).toBe('')
  })

  it('改密失败：显示服务端提示并留在改密模式', async () => {
    mount(App, { attachTo: document.body })
    bindLogin()
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url.endsWith('/auth/login')) return new Response(JSON.stringify({ token: 't', user: { name: 'a', must_change_password: true } }))
      return new Response(JSON.stringify({ code: 'VALIDATION_FAILED', message: '新口令至少 8 位且含字母与数字' }), { status: 400 })
    }))
    const [acct, pwd] = Array.from(document.querySelectorAll<HTMLElement>('#sc-login .fld .v'))
    const btn = document.querySelector<HTMLButtonElement>('#sc-login button.btn-p')!
    acct.textContent = 'admin'
    press(pwd, 'Initial1x')
    btn.click()
    await vi.waitFor(() => expect(btn.textContent).toBe('修 改'))
    press(acct, 'Initial1x')
    press(pwd, 'short')
    btn.click()
    await vi.waitFor(() => expect(document.getElementById('bindToast')!.textContent).toBe('新口令至少 8 位且含字母与数字'))
    expect(btn.textContent).toBe('修 改')
  })
})
