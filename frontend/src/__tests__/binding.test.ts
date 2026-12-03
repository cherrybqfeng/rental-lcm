// 数据绑定：登录 → 合同目录行由 API 数据重建，标记与原型行一致；XSS 与错误路径。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { bindLogin } from '../bind'
import { renderContracts, contractRow } from '../bind/contracts'

const item = (o: any = {}) => ({
  contract_no: 'T-001', tenant: '甲公司', unit_summary: '3|A|1203', area: 500, monthly_rent: 38020.83,
  rent_start: '2027-02-01', end_date: '2030-01-31', lc: 'leasing', ner: 2.28, concession_rate: 0.131, ...o,
})

describe('合同行标记', () => {
  it('列顺序与 class 同原型：10 列，状态/让利徽标', () => {
    const tr = contractRow(item())
    expect(tr.children.length).toBe(10)
    expect(tr.children[3].className).toBe('num')
    expect(tr.children[4].textContent).toBe('¥38,020.83')
    expect(tr.children[7].innerHTML).toBe('<span class="badge b-ok">在租</span>')
    expect(tr.children[8].innerHTML).toBe('<span class="badge b-warn">让利 13.1% ⚠</span>')
    expect(tr.children[9].className).toBe('lnk')
  })
  it('让利率 ≤ 8% 显示 NER；无数据显示 —', () => {
    expect(contractRow(item({ concession_rate: 0.05 })).children[8].textContent).toBe('NER ¥2.28')
    expect(contractRow(item({ ner: null, concession_rate: null, lc: 'terminated' })).children[8].textContent).toBe('—')
  })
  it('租户名按文本写入（不解析 HTML）', () => {
    const tr = contractRow(item({ tenant: '<img src=x onerror=alert(1)>' }))
    expect(tr.querySelector('img')).toBeNull()
    expect(tr.children[1].textContent).toContain('<img')
  })
})

describe('画面绑定', () => {
  beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

  it('renderContracts 重建行、摘要与总数', () => {
    mount(App, { attachTo: document.body })
    renderContracts(document, {
      items: [item(), item({ contract_no: 'T-002', lc: 'expired' })], total: 2,
      summary: { area: 23930, by_lc: { leasing: 1, expired: 1 } },
    })
    const rows = document.querySelectorAll('#sc-contracts tbody tr')
    expect(rows.length).toBe(2)
    expect(document.querySelector('#sc-contracts .pagehead .sub')!.textContent)
      .toBe('在租 1 · 已到期 1 · 退租中 0 · 已终止 0 ｜ 面积合计 23,930 ㎡')
    expect(document.querySelector('#sc-contracts .filters span[style*="margin-left:auto"]')!.textContent).toBe('共 2 条')
    expect(document.getElementById('sc-contracts')!.textContent).not.toContain('131')
  })

  it('登录失败：显示服务端错误，不保存令牌', async () => {
    mount(App, { attachTo: document.body })
    bindLogin()
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ code: 'UNAUTHORIZED', message: '账号或口令错误' }), { status: 401 })))
    const vs = document.querySelectorAll<HTMLElement>('#sc-login .fld .v')
    vs[0].textContent = 'u1'
    for (const ch of 'wrongpass') vs[1].dispatchEvent(new KeyboardEvent('keydown', { key: ch, cancelable: true }))
    expect(vs[1].textContent).toBe('•'.repeat(9))
    document.querySelector<HTMLButtonElement>('#sc-login button.btn-p')!.click()
    await vi.waitFor(() => expect(document.getElementById('bindToast')!.textContent).toBe('账号或口令错误'))
    expect(sessionStorage.getItem('lcm.token')).toBeNull()
    expect(vs[1].textContent).toBe('')
  })

  it('登录成功：保存令牌、拉取合同并切到合同目录', async () => {
    mount(App, { attachTo: document.body })
    bindLogin()
    document.querySelectorAll('.sbtn').forEach((b) => b.addEventListener('click', () => {
      document.querySelectorAll('.screen').forEach((s) => s.classList.remove('on'))
      document.getElementById('sc-' + (b as HTMLElement).dataset.s)!.classList.add('on')
    }))
    const calls: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: any) => {
      calls.push(`${init.method} ${url}`)
      const body = url.endsWith('/auth/login') ? { token: 'tok', user: { name: '张财务', role: '财务' } }
        : url.includes('/contracts') ? { items: [item()], total: 1, summary: { area: 500, by_lc: { leasing: 1 } } }
        : { unread: 4, items: [] }
      return new Response(JSON.stringify(body), { status: 200 })
    }))
    const vs = document.querySelectorAll<HTMLElement>('#sc-login .fld .v')
    vs[0].textContent = 'caiwu_zhang'
    for (const ch of 'Passw0rd!') vs[1].dispatchEvent(new KeyboardEvent('keydown', { key: ch, cancelable: true }))
    document.querySelector<HTMLButtonElement>('#sc-login button.btn-p')!.click()
    await vi.waitFor(() => expect(document.getElementById('sc-contracts')!.classList.contains('on')).toBe(true))
    expect(sessionStorage.getItem('lcm.token')).toBe('tok')
    expect(calls[0]).toBe('POST /api/v1/auth/login')
    expect(document.querySelector('#sc-contracts tbody tr td')!.textContent).toBe('T-001')
    // 头像（首字）+ 姓名 · 角色，结构同原型 <span class="av">财</span>张财务 · 财务
    expect(document.querySelector('#sc-contracts .side .me')!.textContent).toBe('张张财务 · 财务')
    expect(document.querySelector('#sc-contracts .side .bdg')!.textContent).toBe('4')
  })
})
