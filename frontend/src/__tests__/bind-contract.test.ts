// 合同详情 + 新建向导：详情改写三个页签并清掉未接入页签；向导录入→试算→提交→送审。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { renderDetail } from '../bind/detail'
import { bindWizard, parseChip, buildPayload, validate, type WizardState } from '../bind/wizard'

const contract = {
  contract_no: 'C-100', tenant: '甲公司', tenant_id: 'T-000001', unit_summary: '3|A|1203', area: 500, monthly_rent: 38020.83,
  rent_start: '2027-02-01', end_date: '2030-01-31', lc: 'leasing', ner: 2.28, concession_rate: 0.131, pay_terms: '押三付三',
  escalation: 0.05, escalation_base: '上一年度租金', deposit_amount: 114062.49, price_day: 2.5, sign_date: '2026-10-20',
  free_start: '2026-11-01', free_end: '2027-01-31', tax_point: 0.09, account_no: '…9557',
}
const unit = { unit_id: '3|A|1203', rent_area: 500, is_primary: true, start_date: '2027-02-01', end_date: null, split_from: null, unit_status: '在租' }
const bill = (i: number, o: any = {}) => ({
  bill_no: `B${i}`, period_from: '2027-02-01', period_to: '2027-04-30', due_date: '2027-02-05',
  amount: 114062.5, tax_point: 0.09, account_id: '…9557', bill_status: 'pending', overdue_days: 0, ...o,
})

describe('合同详情', () => {
  beforeEach(() => { document.body.innerHTML = '' })
  it('头部、基本信息、房号、收款计划被改写；未接入页签清空并提示', () => {
    mount(App, { attachTo: document.body })
    renderDetail(document, contract, [unit], { items: [bill(1), bill(2, { bill_status: 'overdue', overdue_days: 9 })], total: 228125 })
    expect(document.querySelector('#sc-detail .pagehead h1')!.textContent).toBe('合同 C-100 · 甲公司')
    expect(document.querySelector('#sc-detail .pagehead .sub')!.textContent).toContain('3|A|1203 · 500㎡ · 押三付三 · 第 2 年起递增 5%')
    expect(document.querySelector('#sc-detail .pagehead .acts .badge')!.textContent).toBe('在租 leasing')
    const dv = (label: string) => Array.from(document.querySelectorAll('#dt-basic .dt')).find((e) => e.textContent === label)!.nextElementSibling!
    expect(dv('月租金').textContent).toBe('¥38,020.83')
    expect(dv('到期日').textContent).toBe('2030-01-31')
    expect(dv('NER').nextElementSibling!.textContent).toBe('让利 13.1%')
    expect(dv('退租交还日').textContent).toBe('—')
    expect(dv('生效日').nextElementSibling!.textContent).toBe('')
    expect(document.querySelectorAll('#dt-units tbody tr').length).toBe(1)
    expect(document.querySelectorAll('#dt-plan tbody tr').length).toBe(2)
    expect(document.querySelectorAll('#dt-plan tbody tr')[1].textContent).toContain('逾期 9 天')
    expect(document.querySelector('#dt-plan .card.t > div:last-child')!.textContent).toContain('¥228,125.00')
    expect(document.querySelector('#dt-records')!.textContent).toBe('本页签尚未接入真实数据。')
  })
  it('合同数据按文本写入（不解析 HTML）', () => {
    mount(App, { attachTo: document.body })
    renderDetail(document, { ...contract, tenant: '<img src=x onerror=1>', notice_address: '<b>x</b>' }, [], { items: [], total: 0 })
    expect(document.querySelector('#sc-detail img')).toBeNull()
    expect(document.querySelector('#sc-detail .pagehead h1')!.textContent).toContain('<img')
  })
})

describe('向导纯函数', () => {
  const s = (o: Partial<WizardState> = {}): WizardState => ({
    tenant: { tenant_id: 'T-1', kyc_status: '通过' }, units: [{ unit_id: 'U1', rent_area: 100 }],
    dates: { sign_date: '2026-10-20', effective_date: '2026-10-25', delivery_date: '2026-11-01', rent_start: '2027-02-01', end_date: '2030-01-31' },
    quarterly: 30000, escalationPct: 5, escalationBase: '上一年度租金', chips: [], freeMode: '', ...o,
  })
  it('优惠 chip 解析', () => {
    expect(parseChip('起租免租 3 个月 ✓')).toEqual({ kind: '免租', months: 3 })
    expect(parseChip('装修补贴 150 元/㎡ ✓')).toEqual({ kind: '装修补贴', per_sqm: 150 })
    expect(parseChip('年付 97 折')).toEqual({ kind: '年付折扣', pct: 0.03 })
    expect(parseChip('递增冻结')).toEqual({ kind: '递增冻结' })
  })
  it('校验：缺项、黑名单、准入未过、日期格式', () => {
    expect(validate(s())).toEqual([])
    expect(validate(s({ tenant: null }))[0]).toBe('请选择客户')
    expect(validate(s({ tenant: { blacklist_flag: true } }))[0]).toBe('黑名单客户不得新建合同')
    expect(validate(s({ tenant: { kyc_status: '拒绝' } }))[0]).toBe('客户准入未通过')
    expect(validate(s({ units: [] }))).toContain('请选择房号')
    expect(validate(s({ dates: { ...s().dates, end_date: '2030/1/31' } }))).toContain('到期日格式须为 YYYY-MM-DD')
  })
  it('提交载荷：季度租金 → 月租金；递增 % → 小数', () => {
    const p = buildPayload(s({ chips: ['起租免租 3 个月 ✓'] }))
    expect(p.monthly_rent).toBe(10000)
    expect(p.escalation_rate).toBe(0.05)
    expect(p.rent_concessions).toEqual([{ kind: '免租', months: 3 }])
    expect(p.tenant_id).toBe('T-1')
  })
})

describe('向导端到端（模拟接口）', () => {
  beforeEach(() => { document.body.innerHTML = ''; sessionStorage.setItem('lcm.token', 't') })
  it('选客户/房 → 录入 → 试算 → 提交并送审', async () => {
    mount(App, { attachTo: document.body })
    const calls: { m: string; u: string; body?: any; key?: string }[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: any) => {
      calls.push({ m: init.method, u: url, body: init.body ? JSON.parse(init.body) : undefined, key: init.headers['Idempotency-Key'] })
      const j = (x: any, status = 200) => new Response(JSON.stringify(x), { status })
      if (url.includes('/tenants')) return j({ items: [{ tenant_id: 'T-000001', name: '客户A', tenant_type: '公司', credit_level: 'B', kyc_status: '通过',
        blacklist_flag: false, contact: '李经理', phone: '138****0000', contract_count: 1, outstanding: 0 }], total: 1 })
      if (url.endsWith('/units')) return j([{ unit_id: '3|A|1205', block: 'A', floor_num: 12, rent_area: 200, unit_status: '空置' },
        { unit_id: '2|B|0801', block: 'B', floor_num: 8, rent_area: 150, unit_status: '锁定' }])
      if (url.endsWith('/quotes/calc')) return j({ monthly_rent: 10000, total_receivable: 360000, total_concession: 0, ner: 2.4, concession_rate: 0.131,
        warn: '让利率 13.1% ＞ 8% 需复核', yearly: [{ gross: 120000 }, { gross: 126000 }, { gross: 132300 }] })
      if (url.endsWith('/contracts')) return j({ contract_no: 'C-200' }, 201)
      return j({})
    }))
    const created = vi.fn()
    const notify = vi.fn()
    const w = bindWizard(document, created, notify)
    await w.load()
    document.querySelector<HTMLElement>('#sc-wizard [data-pane="1"] tbody tr')!.click()
    expect(w.state.tenant!.tenant_id).toBe('T-000001')
    const rows = document.querySelectorAll<HTMLElement>('#sc-wizard [data-pane="2"] tbody tr')
    expect(rows.length).toBe(2)
    rows[1].click() // 锁定房号不可选
    expect(w.state.units.length).toBe(0)
    rows[0].click()
    expect(w.state.units).toEqual([{ unit_id: '3|A|1205', rent_area: 200 }])
    const field = (pane: number, label: string) => Array.from(document.querySelectorAll<HTMLElement>(`#sc-wizard [data-pane="${pane}"] .fld`))
      .find((f) => f.querySelector('label')!.textContent!.startsWith(label))!.querySelector<HTMLElement>('.v')!
    const type = (f: HTMLElement, v: string) => { f.textContent = v; f.dispatchEvent(new Event('input')) }
    type(field(3, '签约日'), '2026-10-20')
    type(field(3, '生效日'), '2026-10-25')
    type(field(3, '交付日'), '2026-11-01')
    type(field(3, '免租期止'), '2027-01-31')
    field(3, '免租期止').dispatchEvent(new Event('blur'))
    expect(field(3, '起租日').textContent).toBe('2027-02-01')
    type(field(3, '到期日'), '2030-01-31')
    type(field(4, '季度租金'), '30,000')
    await vi.waitFor(() => expect(document.querySelector('#sc-wizard .calc .ner .v')!.textContent).toBe('¥2.40'))
    expect(document.querySelectorAll('#sc-wizard .calc .row')[0].lastElementChild!.textContent).toBe('¥10,000.00')
    expect(document.querySelector<HTMLElement>('#sc-wizard .calc .warnbar')!.style.display).toBe('')
    document.querySelector<HTMLButtonElement>('#sc-wizard [data-pane="5"] button.btn-p')!.click()
    await vi.waitFor(() => expect(created).toHaveBeenCalledWith('C-200'))
    const post = calls.find((c) => c.m === 'POST' && c.u.endsWith('/contracts'))!
    expect(post.key).toBeTruthy()
    expect(post.body).toMatchObject({
      tenant_id: 'T-000001', rent_start: '2027-02-01', end_date: '2030-01-31', monthly_rent: 10000,
      units: [{ unit_id: '3|A|1205', rent_area: 200 }],
    })
    expect(calls.some((c) => c.u.endsWith('/contracts/C-200/transitions') && c.body.to === 'pending_sign')).toBe(true)
  })
  it('校验不过不发请求', async () => {
    mount(App, { attachTo: document.body })
    const f = vi.fn(async () => new Response('[]'))
    vi.stubGlobal('fetch', f)
    const notify = vi.fn()
    bindWizard(document, vi.fn(), notify)
    document.querySelector<HTMLButtonElement>('#sc-wizard [data-pane="5"] button.btn-p')!.click()
    expect(notify).toHaveBeenCalledWith('请选择客户')
    expect(f).not.toHaveBeenCalled()
  })
})
