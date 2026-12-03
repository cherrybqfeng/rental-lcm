// 退租办理动作：发起 / 测算 / 押金结算 / 完成当前步 / 完结 / 取消。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { bindExitActions, settlementText } from '../bind/exitActions'
import { renderExits } from '../bind/exits'

const ex = (o: any = {}) => ({ no: 'TZ-1', contract_id: 'C-1', reason: 'early', status: 'active', step: 3, done: [1, 2], prev_lc: 'leasing', ...o })

function setup(answers: (string | null)[] = []) {
  document.body.innerHTML = ''
  sessionStorage.setItem('lcm.token', 't')
  mount(App, { attachTo: document.body })
  const notify = vi.fn()
  const reload = vi.fn(async () => {})
  const confirm = vi.fn(() => true)
  const q = [...answers]
  const prompt = vi.fn(() => (q.length ? (q.shift() as string | null) : ''))
  const ctl = bindExitActions(document, { prompt, confirm, notify, reload })
  const calls: { m: string; u: string; b: any }[] = []
  const respond: { next: (u: string) => Response } = { next: () => new Response('{}') }
  vi.stubGlobal('fetch', vi.fn(async (u: string, init: any) => {
    calls.push({ m: init.method, u: u.replace('/api/v1', ''), b: init.body ? JSON.parse(init.body) : null })
    return respond.next(u)
  }))
  return { ctl, notify, reload, confirm, prompt, calls, respond }
}
const btn = (id: string) => document.getElementById(id) as HTMLButtonElement
const err = (code: string, message: string, status = 409) => new Response(JSON.stringify({ code, message }), { status })

describe('动作条', () => {
  it('无选中单据时隐藏；选中后按当前步显示「完成第 N 步」', () => {
    const { ctl } = setup()
    expect(btn('exitDoStep').parentElement!.style.display).toBe('none')
    ctl.setCurrent(ex())
    expect(btn('exitDoStep').parentElement!.style.display).toBe('flex')
    expect(btn('exitDoStep').textContent).toBe('完成第 3 步「协商签署」')
  })
  it('八步全部完成后按钮置灰', () => {
    const { ctl } = setup()
    ctl.setCurrent(ex({ step: 8, done: [1, 2, 3, 4, 5, 6, 7, 8] }))
    expect(btn('exitDoStep').textContent).toBe('八步已全部完成')
    expect(btn('exitDoStep').disabled).toBe(true)
  })
  it('renderExits 选中的单据同步给动作条（含点击 chip 切换）', () => {
    const { ctl } = setup()
    renderExits(document, [ex(), ex({ no: 'TZ-2', reason: 'breach', step: 8 })], () => {}, (e) => ctl.setCurrent(e))
    expect(btn('exitDoStep').textContent).toContain('第 3 步')
    document.querySelectorAll<HTMLElement>('#exitChips .chip')[1].click()
    expect(btn('exitDoStep').textContent).toContain('第 8 步「归档释放」')
  })
})

describe('完成当前步', () => {
  it('确认后调接口并刷新；取消确认不调', async () => {
    const { ctl, calls, reload, confirm, notify } = setup()
    ctl.setCurrent(ex())
    confirm.mockReturnValueOnce(false)
    btn('exitDoStep').click()
    expect(calls.length).toBe(0)
    btn('exitDoStep').click()
    await vi.waitFor(() => expect(reload).toHaveBeenCalled())
    expect(calls[0]).toMatchObject({ m: 'POST', u: '/exits/TZ-1/steps/3/complete' })
    expect(notify).toHaveBeenCalledWith('第 3 步「协商签署」已完成')
  })
  it('服务端闸门错误原样提示（如押金未结算不得完成第 6 步），仍刷新', async () => {
    const { ctl, respond, notify, reload } = setup()
    respond.next = () => err('CONFLICT', '押金未结算，不得进入押金处理完成')
    ctl.setCurrent(ex({ step: 6, done: [1, 2, 3, 4, 5] }))
    btn('exitDoStep').click()
    await vi.waitFor(() => expect(notify).toHaveBeenCalledWith('押金未结算，不得进入押金处理完成'))
    expect(reload).toHaveBeenCalled()
  })
  it('原型里的「提交并流转」演示按钮改接真实动作（不再弹演示提示）', async () => {
    const { ctl, calls } = setup()
    ctl.setCurrent(ex())
    const demo = Array.from(document.querySelectorAll<HTMLElement>('#exitPanes button')).find((b) => b.textContent!.startsWith('提交并流转'))!
    expect(demo.hasAttribute('onclick')).toBe(false)
    demo.click()
    await vi.waitFor(() => expect(calls.length).toBe(1))
    expect(calls[0].u).toBe('/exits/TZ-1/steps/3/complete')
  })
})

describe('测算 / 押金 / 完结', () => {
  it('费用测算：展示分项与应退 / 应补缴', async () => {
    const { ctl, respond, notify, calls } = setup(['120', '2', '2026-12-04'])
    respond.next = () => new Response(JSON.stringify({ deposit: 3000, total_deduct: 3500, arrears: 1000, penalty: 2000, concession_clawback: 0,
      occupation_fee: 300, utilities: 200, balance: -500, direction: '应补缴', refund_due_date: null }))
    ctl.setCurrent(ex())
    btn('exitSettle').click()
    await vi.waitFor(() => expect(notify).toHaveBeenCalled())
    expect(calls[0]).toMatchObject({ u: '/exits/TZ-1/settlement', b: { utilities: 120, overdue_days: 2, acceptance_date: '2026-12-04' } })
    expect(notify.mock.calls[0][0]).toContain('应补缴 ¥500.00')
    expect(settlementText({ deposit: 1, total_deduct: 0, arrears: 0, penalty: 0, concession_clawback: 0, occupation_fee: 0, utilities: 0, balance: 1, direction: '应退' }))
      .toContain('应退 ¥1.00')
  })
  it('日期格式错误不发请求', () => {
    const { ctl, calls, notify } = setup(['0', '0', '2026/12/4'])
    ctl.setCurrent(ex())
    btn('exitSettle').click()
    expect(notify).toHaveBeenCalledWith('日期格式须为 YYYY-MM-DD')
    expect(calls.length).toBe(0)
  })
  it('押金结算 / 完结', async () => {
    const { ctl, calls, reload } = setup(['2026-12-04'])
    ctl.setCurrent(ex({ step: 8, done: [1, 2, 3, 4, 5, 6, 7] }))
    btn('exitDeposit').click()
    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(1))
    expect(calls[0]).toMatchObject({ u: '/exits/TZ-1/deposit-settlement', b: { acceptance_date: '2026-12-04', deduct_items: [] } })
    btn('exitClose').click()
    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(2))
    expect(calls[1].u).toBe('/exits/TZ-1/close')
  })
})

describe('取消 / 发起', () => {
  it('取消须填原因；填了才调接口（含原型演示「取消退租」按钮）', async () => {
    const { ctl, calls, notify, prompt } = setup([''])
    ctl.setCurrent(ex())
    btn('exitCancel').click()
    expect(notify).toHaveBeenCalledWith('取消退租须填写原因')
    expect(calls.length).toBe(0)
    prompt.mockReturnValueOnce('客户续租')
    Array.from(document.querySelectorAll<HTMLElement>('#exitPanes button')).find((b) => b.textContent === '取消退租')!.click()
    await vi.waitFor(() => expect(calls.length).toBe(1))
    expect(calls[0]).toMatchObject({ u: '/exits/TZ-1/cancel', b: { reason: '客户续租' } })
  })
  it('发起退租：合同号 / 类型 / 日期', async () => {
    const { calls, notify } = setup(['C-9', '提前退租', '2027-03-31'])
    document.querySelector<HTMLElement>('#sc-exit .pagehead .acts .btn-p')!.click()
    await vi.waitFor(() => expect(calls.length).toBe(1))
    expect(calls[0]).toMatchObject({ m: 'POST', u: '/exits', b: { contract_id: 'C-9', reason: 'early', planned_exit_date: '2027-03-31' } })
    await vi.waitFor(() => expect(notify).toHaveBeenCalledWith(expect.stringContaining('（提前退租）')))
  })
  it('类型填错 / 取消输入不发请求；未登录先提示', () => {
    const a = setup(['C-9', '乱写'])
    document.querySelector<HTMLElement>('#sc-exit .pagehead .acts .btn-p')!.click()
    expect(a.notify).toHaveBeenCalledWith('退租类型须为：提前退租 / 到期退租 / 违约清退')
    expect(a.calls.length).toBe(0)
    const b = setup()
    sessionStorage.clear()
    b.ctl.setCurrent(ex())
    btn('exitDoStep').click()
    expect(b.notify).toHaveBeenCalledWith('请先登录')
  })
})
