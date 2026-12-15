// 纯函数：表单校验 / 收款分配 / 向导 / 矩阵 / 格式化 / CSV
import { describe, it, expect } from 'vitest'
import { isDate, validateValues, type FormSpec } from '../lib/forms'
import { allocate, parseAmount, validatePay, validateWriteOff, type PayBill } from '../lib/payments'
import { buildPayload, CONCESSION_OPTIONS, freeSpanLabel, listPrice, nextDay, propFreeDays, propertyArea, propertyMonthly, rentFreeDays, totalArea, validateForQuote, validateWizard, type WizardState } from '../lib/wizard'
import { buildGrid, cellClass, colKey, floorLabel } from '../lib/matrix'
import { billStatus, dash, fmtMoney, fmtPct, lcLabel, NEXT_LC, settlementText, todayLocal } from '../lib/format'
import { csvCell, toCsv } from '../lib/csv'
import { errMsg } from '../lib/errors'
import { ApiError } from '../api/client'

describe('表单校验', () => {
  const spec: FormSpec = {
    title: 't',
    fields: [
      { key: 'date', label: '日期', type: 'date', required: true },
      { key: 'amt', label: '金额', type: 'number', min: 0, max: 100 },
      { key: 'note', label: '备注', maxLength: 5 },
    ],
    rows: { key: 'items', title: '扣项', requiredWhenUsed: ['basis'], columns: [{ key: 'item', label: '项目' }, { key: 'amount', label: '金额', type: 'number' }, { key: 'basis', label: '依据' }] },
  }
  it('日期：格式与真实存在', () => {
    expect(isDate('2026-12-04')).toBe(true)
    for (const bad of ['2026/12/04', '2026-13-45', '2026-02-30', '', '26-1-1']) expect(isDate(bad)).toBe(false)
  })
  it('必填 / 日期 / 数字 / 最小值 / 长度', () => {
    expect(validateValues(spec, { date: '' })).toBe('请填写「日期」')
    expect(validateValues(spec, { date: '2026-02-30' })).toBe('「日期」格式须为 YYYY-MM-DD')
    expect(validateValues(spec, { date: '2026-12-04', amt: 'x' })).toBe('「金额」须为数字')
    expect(validateValues(spec, { date: '2026-12-04', amt: '-1' })).toBe('「金额」不得小于 0')
    expect(validateValues(spec, { date: '2026-12-04', amt: '100.01' })).toBe('「金额」不得超过 100')
    expect(validateValues(spec, { date: '2026-12-04', note: '123456' })).toBe('「备注」不得超过 5 字')
    expect(validateValues(spec, { date: '2026-12-04', amt: '5', items: [] })).toBeNull()
  })
  it('扣项行：填了任一格则依据必填；整行空忽略；金额须数字', () => {
    const base = { date: '2026-12-04' }
    expect(validateValues(spec, { ...base, items: [{ item: '清洁', amount: '', basis: '' }] })).toBe('扣项第 1 行：请填写「依据」')
    expect(validateValues(spec, { ...base, items: [{ item: '', amount: '', basis: '' }] })).toBeNull()
    expect(validateValues(spec, { ...base, items: [{ item: '清洁', amount: 'abc', basis: 'B1' }] })).toBe('扣项第 1 行：「金额」须为数字')
  })
})

describe('收款分配', () => {
  const bill = (o: Partial<PayBill> = {}): PayBill => ({ bill_no: 'B', contract_id: 'C', tenant: 'T', cat: '房租', due_date: '2026-05-05', amount: 100, received: 0, outstanding: 100, bill_status: 'pending', overdue_days: 0, ...o })
  it('按到期日先后分配，余额不足则部分核销', () => {
    const a = allocate(150, [bill({ bill_no: 'L', due_date: '2026-08-05' }), bill({ bill_no: 'E' })])
    expect(a.map((x) => [x.bill.bill_no, x.amount])).toEqual([['E', 100], ['L', 50]])
  })
  it('以分为单位无浮点误差', () => {
    expect(allocate(0.3, [bill({ outstanding: 0.1, bill_no: 'a' }), bill({ outstanding: 0.2, bill_no: 'b', due_date: '2026-06-01' })]).map((x) => x.amount)).toEqual([0.1, 0.2])
  })
  it('解析与校验', () => {
    expect(parseAmount('¥ 1,234.567')).toBe(1234.57)
    expect(parseAmount('abc')).toBe(0)
    expect(validatePay(10, [])).toBe('请选择要核销的账单')
    expect(validatePay(0, [bill()])).toBe('请填写收款金额')
    expect(validatePay(100.01, [bill()])).toContain('超过所选账单未收合计')
    expect(validatePay(100, [bill()])).toBeNull()
  })
  it('全额 / 部分核销分别校验合计边界', () => {
    const bills = [bill({ bill_no: 'E', outstanding: 100 }), bill({ bill_no: 'L', due_date: '2026-08-01', outstanding: 80 })]
    expect(validateWriteOff(180, bills, 'full')).toBeNull()
    expect(validateWriteOff(179.99, bills, 'full')).toContain('全额核销金额须等于')
    expect(validateWriteOff(181, bills, 'full')).toContain('超过')
    expect(validateWriteOff(100, bills, 'partial')).toBeNull()
    expect(validateWriteOff(180, bills, 'partial')).toContain('部分核销金额须小于')
    expect(validateWriteOff(0, bills, 'partial')).toContain('请填写收款金额')
  })
})

describe('新建合同向导', () => {
  const s = (o: Partial<WizardState> = {}): WizardState => ({
    billing: { entityId: 1, accountId: 2, taxRateId: null, needInvoice: false },
    tenant: { tenant_id: 'T-1', kyc_status: '通过' }, units: [{ unit_id: 'U1', rent_area: 100 }],
    dates: { sign_date: '2026-10-20', effective_date: '2026-10-25', delivery_date: '2026-11-01',
      rent_start: '2027-02-01', end_date: '2030-01-31', prop_start_date: '2026-10-25' },
    quarterly: 30000, contractArea: 165.5, escalationPct: 5, escalationBase: '上一年度租金',
    propertyUnitPrice: 8, propertyArea: null,   // 物业费预填 8；计算面积预填 = 合同面积
    chips: [], freeMode: '', propFreeMode: '', payTerms: '押三付三', depositMonths: 3, ...o,
  })
  it('起租日 = 免租期止次日；单价由季度租金折算', () => {
    expect(nextDay('2027-01-31')).toBe('2027-02-01')
    expect(nextDay('2026-12-31')).toBe('2027-01-01')
    expect(totalArea(s())).toBe(100)
    expect(listPrice(s())).toBeCloseTo((10000 * 12) / 365 / 100, 8)
    expect(listPrice(s({ units: [] }))).toBe(0)
  })
  it('免租 X：租金由日期折算、物业 = 生效日 − 物业起算日，按日历月展示', () => {
    const base = s({ dates: { ...s().dates, free_start: '2027-01-01', free_end: '2027-03-31',
      effective_date: '2027-01-01', prop_start_date: '2026-10-01' } })
    expect(rentFreeDays(base)).toBe(90)
    expect(freeSpanLabel(90, '2027-01-01')).toBe('3 个月')
    expect(freeSpanLabel(95, '2027-01-01')).toBe('3 个月 5 天')
    expect(freeSpanLabel(20, '2027-01-01')).toBe('20 天')
    // 物业 X = 生效日 − 物业起算日 = 92 天
    expect(propFreeDays(base)).toBe(92)
    // 物业起算日缺省 = 生效日 → X = 0
    expect(propFreeDays(s())).toBe(0)
    expect(buildPayload(base)).toMatchObject({ rent_free_mode: '', prop_free_mode: '' })
    expect(buildPayload(s({ freeMode: 'back_zero', propFreeMode: 'spread' })))
      .toMatchObject({ rent_free_mode: 'back_zero', prop_free_mode: 'spread' })
  })
  it('校验：缺项 / 黑名单 / 准入未过 / 日期格式', () => {
    expect(validateWizard(s())).toEqual([])
    // 交付日为非必填，留空也能通过校验
    expect(validateWizard(s({ dates: { ...s().dates, delivery_date: '' } }))).toEqual([])
    // 交付日完全不参与实时测算校验：即使格式非法，也只在提交前校验提示
    const badDelivery = s({ dates: { ...s().dates, delivery_date: '2026/11/01' } })
    expect(validateWizard(badDelivery)).toContain('交付日格式须为 YYYY-MM-DD')
    expect(validateForQuote(badDelivery)).not.toContain('交付日格式须为 YYYY-MM-DD')
    expect(validateForQuote(s())).toEqual([])
    expect(validateWizard(s({ billing: { ...s().billing, entityId: null } }))[0]).toBe('请选择合作主体')
    expect(validateWizard(s({ billing: { ...s().billing, accountId: null } }))[0]).toBe('请选择收款账号')
    expect(validateWizard(s({ tenant: null }))[0]).toBe('请选择客户')
    expect(validateWizard(s({ tenant: { blacklist_flag: true } }))[0]).toBe('黑名单客户不得新建合同')
    expect(validateWizard(s({ tenant: { kyc_status: '拒绝' } }))[0]).toContain('准入未通过')
    expect(validateWizard(s({ tenant: { tenant_id: 'T-1', kyc_status: '通过', source_channel: '中介' } }))).toContain('客户获客渠道为中介但未绑定中介，请先到客户档案维护')
    expect(validateWizard(s({ units: [] }))).toContain('请选择房号')
    expect(validateWizard(s({ dates: { ...s().dates, end_date: '2030/1/31' } }))).toContain('到期日格式须为 YYYY-MM-DD')
    expect(validateWizard(s({ dates: { ...s().dates, prop_start_date: '' } }))).toContain('请填写起算日')
    expect(validateWizard(s({ quarterly: 0 }))).toContain('请填写季度租金')
    expect(validateWizard(s({ contractArea: -1 }))).toContain('合同面积须大于 0')
  })
  it('实时测算仅校验 8 项齐备条件，逐项提示且与交付日无关', () => {
    expect(validateForQuote(s())).toEqual([])
    const empty = s({ dates: { ...s().dates, effective_date: '', end_date: '', rent_start: '', prop_start_date: '', delivery_date: '2026/11/01' },
      quarterly: 0, contractArea: null, propertyUnitPrice: 0, propertyArea: null })
    expect(validateForQuote(empty)).toEqual([
      '请填写生效日', '请填写到期日', '请填写起租日', '请填写起算日',
      '请填写季度租金', '请填写合同面积', '请填写物业费', '请填写计算面积',
    ])
    const badDate = s({ dates: { ...s().dates, prop_start_date: '2026/10/25', delivery_date: '2026/11/01' } })
    expect(validateForQuote(badDate)).toContain('起算日格式须为 YYYY-MM-DD')
    expect(validateForQuote(badDate)).not.toContain('交付日格式须为 YYYY-MM-DD')
    // 合作主体 / 客户 / 房号 / 签约日缺失不阻断测算
    expect(validateForQuote(s({ billing: { entityId: null, accountId: null, taxRateId: null, needInvoice: true },
      tenant: null, units: [], dates: { ...s().dates, sign_date: '' } }))).toEqual([])
  })
  it('合同面积手动录入并进入提交载荷；计租面积由房源汇总不随之变化', () => {
    expect(buildPayload(s()).contract_area).toBe(165.5)
    const p = buildPayload(s({ contractArea: 200 }))
    expect(p.contract_area).toBe(200)
    expect(totalArea(s({ contractArea: 200 }))).toBe(100)
  })
  it('提交载荷：季度租金 → 月租金；递增 % → 小数；优惠按选中项', () => {
    const p = buildPayload(s({ chips: ['0', '2'] }))
    expect(p.monthly_rent).toBe(10000)
    expect(p.escalation_rate).toBe(0.05)
    expect(p.rent_concessions).toEqual([CONCESSION_OPTIONS[0].c, CONCESSION_OPTIONS[2].c])
    expect(p.tenant_id).toBe('T-1')
    expect(p.entity_id).toBe(1)
    expect(p.account_id).toBe(2)
    expect(p.tax_rate_id).toBeNull()
    expect(p.need_invoice).toBe(false)
    // 成交渠道由客户获客渠道绑定的中介带入
    expect(p.agent_id).toBeNull()
    expect(buildPayload(s({ tenant: { tenant_id: 'T-1', kyc_status: '通过', source_channel: '中介', source_agent_id: 'A-1' } })).agent_id).toBe('A-1')
    // 不开票时不下发税率字典（后端固定 0%）
    expect(p.tax_rate_id).toBeNull()
    expect(buildPayload(s({ billing: { entityId: 3, accountId: 4, taxRateId: 5, needInvoice: true } }))).toMatchObject({
      entity_id: 3, account_id: 4, tax_rate_id: 5, need_invoice: true,
    })
    expect(buildPayload(s({ billing: { entityId: 3, accountId: 4, taxRateId: 5, needInvoice: false } })).tax_rate_id).toBeNull()
    expect(p.rent_start).toBe('2027-02-01')
    expect(p.quarterly_rent).toBe(30000)
    expect(p.escalation_base).toBe('上一年度租金')
  })
  it('物业费预填 8；计算面积预填 = 合同面积，手改后随载荷提交', () => {
    expect(propertyArea(s())).toBe(165.5)
    expect(propertyMonthly(s())).toBe(1324)
    expect(propertyArea(s({ propertyArea: 120 }))).toBe(120)
    expect(propertyMonthly(s({ propertyUnitPrice: 5.5, propertyArea: 120 }))).toBe(660)
    const p = buildPayload(s({ propertyUnitPrice: 5.5, propertyArea: 120 }))
    expect(p.prop_unit_price).toBe(5.5)
    expect(p.prop_area).toBe(120)
    expect(p.prop_price_month).toBe(660)
    expect(propertyArea(s({ propertyArea: null, contractArea: null }))).toBeNull()
    expect(validateWizard(s({ propertyArea: -1 }))).toContain('物业计算面积须大于 0')
  })
  it('物业期间随提交载荷保存，到期日可留空由后端默认', () => {
    const p = buildPayload(s({ dates: { ...s().dates, prop_start_date: '2027-02-01', prop_end_date: '2030-01-31' } }))
    expect(p.prop_start_date).toBe('2027-02-01')
    expect(p.prop_end_date).toBe('2030-01-31')
    expect(validateWizard(s())).toEqual([])
  })
})

describe('出租矩阵', () => {
  const u = (o: any = {}) => ({ room: '1203', floor_num: 12, unit_status: '空置', ...o })
  it('列键 / 楼层名 / 状态类', () => {
    expect(colKey(u())).toBe('03')
    expect(colKey(u({ room: '0910', floor_num: 9 }))).toBe('10')
    expect(colKey(u({ room: '2091', floor_num: 2 }))).toBe('091')
    expect([floorLabel(1), floorLabel(10), floorLabel(12), floorLabel(21)]).toEqual(['一层', '十层', '十二层', '二十一层'])
    expect(cellClass(u({ unit_status: '在租' }))).toBe('st-lea')
    expect(cellClass(u({ unit_status: '在租', contract_lc: 'expired' }))).toBe('st-exp')
    expect(['空置', '锁定', '退租中', '整备中'].map((x) => cellClass(u({ unit_status: x })))).toEqual(['st-vac', 'st-loc', 'st-exi', 'st-pre'])
  })
  it('网格：列升序、楼层升序、按楼层+列取单元', () => {
    const g = buildGrid([u(), u({ room: '1204' }), u({ room: '0910', floor_num: 9 })])
    expect(g.cols).toEqual(['03', '04', '10'])
    expect(g.floors).toEqual([9, 12])
    expect(g.at(12, '04')?.room).toBe('1204')
    expect(g.at(9, '03')).toBeUndefined()
  })
})

describe('格式化', () => {
  it('本地日期不是 UTC 日期', () => {
    expect(todayLocal(new Date(2026, 11, 4, 0, 30))).toBe('2026-12-04')
    expect(todayLocal(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05')
  })
  it('金额 / 占位 / 状态标签', () => {
    expect(fmtMoney(38020.83)).toBe('¥38,020.83')
    expect(fmtMoney(null)).toBe('¥0.00')
    expect(fmtMoney(-299.5)).toBe('-¥299.50')
    expect(fmtPct(0.131)).toBe('13.1%')
    expect(dash('')).toBe('—')
    expect(dash(0)).toBe('0')
    expect(lcLabel('leasing')).toEqual(['在租', 'b-ok'])
    expect(lcLabel('???')).toEqual(['???', 'b-gray'])
    expect(billStatus({ bill_status: 'pending' })).toEqual(['待核销', 'b-info'])
    expect(billStatus({ bill_status: 'partial' })).toEqual(['部分核销', 'b-warn'])
    expect(billStatus({ bill_status: 'paid' })).toEqual(['已核销', 'b-ok'])
    expect(billStatus({ bill_status: 'overdue', overdue_days: 9 })).toEqual(['逾期 9 天', 'b-bad'])
  })
  it('合同可手动流转：退租 / 终止不在此列', () => {
    const all = Object.values(NEXT_LC).flat().map((x) => x.to)
    expect(all).not.toContain('vacating')
    expect(all).not.toContain('terminated')
    expect(NEXT_LC.pending_sign[0].to).toBe('signed')
  })
  it('费用测算文案', () => {
    const t = settlementText({ deposit: 3000, total_deduct: 3500, arrears: 1000, penalty: 2000, concession_clawback: 0, occupation_fee: 300, utilities: 200, balance: -500, direction: '应补缴' })
    expect(t).toContain('应补缴 ¥500.00')
    expect(t).toContain('违约金 ¥2,000.00')
  })
})

describe('CSV 导出', () => {
  it('带 BOM、转义引号与逗号、换行', () => {
    const c = toCsv(['a', 'b'], [['x,y', 'say "hi"'], [1, null]])
    expect(c.startsWith('﻿')).toBe(true)
    expect(c).toContain('"x,y","say ""hi"""')
    expect(c.split('\r\n')[2]).toBe('1,')
  })
  it('公式注入防护：= + - @ 开头的文本前加单引号；负数不受影响', () => {
    expect(csvCell('=SUM(A1)')).toBe("'=SUM(A1)")
    expect(csvCell('@cmd')).toBe("'@cmd")
    expect(csvCell('+1+1')).toBe("'+1+1")
    expect(csvCell(-12.5)).toBe('-12.5')
  })
})

describe('错误文案', () => {
  it('服务端错误含逐字段原因；客户端校验错误原样；网络错误统一', () => {
    expect(errMsg(new ApiError(422, 'VALIDATION_FAILED', '日期链校验未通过', [{ field: 'x', reason: '起租日须 = 免租结束次日' }]))).toBe('日期链校验未通过：起租日须 = 免租结束次日')
    expect(errMsg(new Error('提前量须为非负整数'))).toBe('提前量须为非负整数')
    expect(errMsg(new TypeError('Failed to fetch'))).toBe('网络错误，请稍后重试')
  })
})
