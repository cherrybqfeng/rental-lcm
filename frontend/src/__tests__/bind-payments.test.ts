// 登记收款（真实核销）与退出登录。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { allocate, parseAmount, validatePay, bindPayments, type PayBill } from '../bind/payments'
import { billRow } from '../bind/ledger'
import { initBinding } from '../bind'

const bill = (o: Partial<PayBill> = {}): PayBill => ({
  bill_no: 'B1', contract_id: 'C-1', tenant: '客户A', cat: '房租', due_date: '2026-05-05', amount: 100, received: 0,
  outstanding: 100, bill_status: 'overdue', overdue_days: 9, period_from: '2026-05-01', ...o,
})

describe('分配与校验', () => {
  it('按到期日先后分配，余额不足则部分核销', () => {
    const a = allocate(150, [bill({ bill_no: 'L', due_date: '2026-08-05' }), bill({ bill_no: 'E', due_date: '2026-05-05' })])
    expect(a.map((x) => [x.bill.bill_no, x.amount])).toEqual([['E', 100], ['L', 50]])
  })
  it('金额以分为单位不产生浮点误差', () => {
    const a = allocate(0.3, [bill({ outstanding: 0.1, bill_no: 'a' }), bill({ outstanding: 0.2, bill_no: 'b', due_date: '2026-06-01' })])
    expect(a.map((x) => x.amount)).toEqual([0.1, 0.2])
  })
  it('解析金额：千分位 / ¥ / 空白', () => {
    expect(parseAmount('¥ 1,234.567')).toBe(1234.57)
    expect(parseAmount('abc')).toBe(0)
  })
  it('校验：未选账单 / 金额为 0 / 超过所选未收', () => {
    expect(validatePay(10, [])).toBe('请选择要核销的账单')
    expect(validatePay(0, [bill()])).toBe('请填写收款金额')
    expect(validatePay(100.01, [bill()])).toContain('超过所选账单未收合计')
    expect(validatePay(100, [bill()])).toBeNull()
  })
  it('台账行：未收 > 0 才有「核销」入口，已核销没有', () => {
    const open = billRow({ ...bill(), period_to: '2026-07-31' } as any)
    expect(open.querySelector('.lnk[data-pay="B1"]')!.textContent).toBe('核销')
    expect(billRow({ ...bill({ outstanding: 0, bill_status: 'paid' }), period_to: '2026-07-31' } as any).querySelector('.lnk')).toBeNull()
  })
})

describe('登记收款弹层', () => {
  beforeEach(() => { document.body.innerHTML = ''; sessionStorage.setItem('lcm.token', 't') })

  const setup = () => {
    mount(App, { attachTo: document.body })
    const notify = vi.fn()
    const saved = vi.fn(async () => {})
    const pay = bindPayments(saved, notify)
    pay.setBills([bill({ bill_no: 'E', due_date: '2026-05-05' }), bill({ bill_no: 'L', due_date: '2026-08-05', period_from: '2026-08-01' }),
      bill({ bill_no: 'P', outstanding: 0, bill_status: 'paid' })])
    return { pay, notify, saved }
  }
  const field = (id: string) => document.getElementById(id) as HTMLInputElement

  it('打开：只列待核销账单，指定账单预选并预填未收金额', () => {
    const { pay } = setup()
    pay.open('L')
    expect(document.getElementById('payModal')!.classList.contains('on')).toBe(true)
    expect(document.querySelectorAll('#payLeft .bill').length).toBe(2)
    expect(document.querySelector<HTMLInputElement>('#payLeft .bill[data-bill="L"] input')!.checked).toBe(true)
    expect(field('payAmount').value).toBe('100.00')
    expect(document.getElementById('payAllocBody')!.textContent).toContain('C-1')
  })

  it('保存：按到期日逐张核销，带幂等键与备注；成功后关闭并刷新', async () => {
    const { pay, saved } = setup()
    const calls: any[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: any) => {
      calls.push({ u: url, b: JSON.parse(init.body), key: init.headers['Idempotency-Key'] })
      return new Response('{}')
    }))
    pay.open()
    document.querySelectorAll<HTMLInputElement>('#payLeft .bill input').forEach((c) => c.click())
    field('payAmount').value = '150'
    field('payVoucher').value = 'TF-001'
    field('payRemark').value = '部分付款'
    ;(window as any).savePay(false)
    await vi.waitFor(() => expect(saved).toHaveBeenCalled())
    expect(calls.map((c) => [c.u, c.b.amount])).toEqual([['/api/v1/receivables/E/write-off', 100], ['/api/v1/receivables/L/write-off', 50]])
    expect(calls[0].b).toMatchObject({ voucher_no: 'TF-001' })
    expect(calls[0].b.remark).toContain('方式：银行转账')
    expect(calls[0].b.remark).toContain('部分付款')
    expect(calls[0].key).toBeTruthy()
    expect(calls[0].key).not.toBe(calls[1].key)
    expect(document.getElementById('payModal')!.classList.contains('on')).toBe(false)
  })

  it('勾选不因搜索过滤丢失；重新打开弹层不沿用上次勾选', () => {
    const { pay } = setup()
    pay.open()
    document.querySelector<HTMLInputElement>('#payLeft .bill[data-bill="E"] input')!.click()
    const search = document.querySelector<HTMLInputElement>('#payLeft input.inp')!
    search.value = '不存在'
    search.oninput!(new Event('input'))
    expect(document.querySelectorAll('#payLeft .bill').length).toBe(0)
    search.value = ''
    search.oninput!(new Event('input'))
    expect(document.querySelector<HTMLInputElement>('#payLeft .bill[data-bill="E"] input')!.checked).toBe(true)
    pay.open()
    expect(document.querySelectorAll('#payLeft .bill input:checked').length).toBe(0)
  })

  it('校验不过不发请求；支票须填票据号', async () => {
    const { pay, notify } = setup()
    const f = vi.fn()
    vi.stubGlobal('fetch', f)
    pay.open('E')
    field('payAmount').value = '999'
    ;(window as any).savePay(false)
    expect(notify.mock.calls.at(-1)![0]).toContain('超过所选账单未收合计')
    field('payAmount').value = '50'
    field('payMethod').value = '支票'
    ;(window as any).savePay(false)
    expect(notify.mock.calls.at(-1)![0]).toBe('支票方式须填写票据号码')
    expect(f).not.toHaveBeenCalled()
  })

  it('第二张失败：提示已成功数量并仍刷新台账；重试沿用同一幂等键', async () => {
    const { pay, notify, saved } = setup()
    const keys: string[] = []
    let n = 0
    vi.stubGlobal('fetch', vi.fn(async (_u: string, init: any) => {
      keys.push(init.headers['Idempotency-Key'])
      n++
      return n === 2 ? new Response(JSON.stringify({ code: 'VALIDATION_FAILED', message: '核销金额超过未收余额' }), { status: 400 }) : new Response('{}')
    }))
    pay.open()
    document.querySelectorAll<HTMLInputElement>('#payLeft .bill input').forEach((c) => c.click())
    field('payAmount').value = '150'
    ;(window as any).savePay(false)
    await vi.waitFor(() => expect(notify.mock.calls.at(-1)![0]).toContain('已核销 1/2 张后失败：核销金额超过未收余额'))
    expect(saved).toHaveBeenCalled()
    expect(document.getElementById('payModal')!.classList.contains('on')).toBe(true)
    ;(window as any).savePay(false)
    await vi.waitFor(() => expect(keys.length).toBe(4))
    expect(keys[2]).toBe(keys[0]) // 第一张重试沿用同键 → 服务端幂等，不会重复核销
  })
})

describe('退出登录', () => {
  it('点侧栏用户块 → 确认 → 调 logout、清令牌、刷新页面', async () => {
    document.body.innerHTML = ''
    mount(App, { attachTo: document.body })
    sessionStorage.setItem('lcm.token', 't')
    const calls: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (u: string, init: any) => {
      calls.push(`${init.method} ${u}`)
      if (u.includes('/auth/me')) return new Response(JSON.stringify({ user: { name: '张', role: '财务' } }))
      if (u.includes('/reminders/rules')) return new Response('[]')
      if (u.includes('/receivables')) return new Response(JSON.stringify({ items: [], total: 0, totals: { receivable: 0, received: 0, outstanding: 0 } }))
      return new Response(JSON.stringify({ items: [], total: 0, unread: 0, summary: { area: 0 } }))
    }))
    const reload = vi.fn()
    vi.stubGlobal('location', { ...window.location, reload, origin: 'http://x' })
    const conf = vi.spyOn(window, 'confirm')
    await initBinding()
    const me = document.querySelector<HTMLElement>('#sc-contracts .side .me')!
    expect(me.title).toBe('点击退出登录')
    conf.mockReturnValueOnce(false)
    me.click()
    expect(calls.some((c) => c.includes('/auth/logout'))).toBe(false)
    conf.mockReturnValueOnce(true)
    me.click()
    await vi.waitFor(() => expect(reload).toHaveBeenCalled())
    expect(calls).toContain('POST /api/v1/auth/logout')
    expect(sessionStorage.getItem('lcm.token')).toBeNull()
  })
})
