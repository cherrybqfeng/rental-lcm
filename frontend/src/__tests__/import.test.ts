// 存量导入向导与月度对账页面
import { describe, it, expect, beforeEach } from 'vitest'
import { dialog } from '../stores/dialog'
import { ME, mockApi, mountApp, settle } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

const admin = () => ME(['admin.manage:full', 'contract.view:full', 'receivable.manage:full', 'user.view:full'])
const base = {
  'GET /reminders': () => ({ items: [], unread: 0, total: 0 }),
  'GET /imports': () => ({ items: [], total: 0 }),
}
const targets = [{ key: 'contract_no', label: '合同号', required: true }, { key: 'tenant', label: '承租人', required: true }, { key: 'remark', label: '备注', required: false }]
const batch = (o: any = {}) => ({ import_id: 'IMP-1', source: 'contract_catalog', filename: 'a.csv', status: 'uploaded', headers: ['合同号', '承租人', '备注'],
  mapping: { 合同号: 'contract_no', 承租人: 'tenant' }, total: 2, report: null, result: null, targets, sample: [['C-1', '甲', '']], created_by: 'x', created_at: '', ...o })

function pickFile(w: any, name = 'a.csv') {
  const input = w.find('input[type=file]').element as HTMLInputElement
  Object.defineProperty(input, 'files', { value: [new File(['x'], name)], configurable: true })
  return w.find('input[type=file]').trigger('change')
}

describe('存量导入向导', () => {
  it('上传（FormData：file + source）→ 自动映射 → 必填缺失禁用校验 → 校验 → 有错误禁用导入', async () => {
    const calls = mockApi({ ...base, 'GET /auth/me': () => admin(),
      'POST /imports': () => batch(),
      'PUT /imports/IMP-1/mapping': (c) => batch({ status: 'validated', mapping: c.body.mapping, report: { total: 2, valid: 1, error_rows: 1,
        errors: [{ row: 3, field: 'tenant', message: '承租人必填' }], warnings: [{ row: 2, field: 'tenant', message: '客户「甲」不存在，将新建' }] } }) })
    const { w } = await mountApp('/imports?source=contract_catalog')
    await pickFile(w); await settle()
    const up = calls.find((c) => c.method === 'POST' && c.path === '/imports')!
    expect(up.body instanceof FormData).toBe(true)
    expect((up.body as FormData).get('source')).toBe('contract_catalog')
    expect(w.text()).toContain('字段映射')
    // 取消「承租人」的映射 → 必填缺失，校验按钮禁用
    const sels = w.findAll('.card .tb select')
    await sels[1].setValue('')
    expect(w.text()).toContain('必填字段未映射：承租人')
    expect((w.findAll('.card .btn-p').find((b) => b.text() === '校验')!.element as HTMLButtonElement).disabled).toBe(true)
    await sels[1].setValue('tenant')
    await w.findAll('.card .btn-p').find((b) => b.text() === '校验')!.trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'PUT')!.body).toEqual({ mapping: { 合同号: 'contract_no', 承租人: 'tenant' } })
    expect(w.findAll('.kpi .v').map((e) => e.text())).toEqual(['2', '1', '1', '1'])
    expect(w.text()).toContain('承租人必填')
    expect((w.findAll('.btn-p').find((b) => b.text().startsWith('导入'))!.element as HTMLButtonElement).disabled).toBe(true)
  })

  it('无错误：确认后执行并显示三总数核对', async () => {
    const calls = mockApi({ ...base, 'GET /auth/me': () => admin(), 'POST /imports': () => batch(),
      'PUT /imports/IMP-1/mapping': () => batch({ status: 'validated', report: { total: 2, valid: 2, error_rows: 0, errors: [], warnings: [] } }),
      'POST /imports/IMP-1/execute': () => batch({ status: 'executed', report: { total: 2, valid: 2, error_rows: 0, errors: [], warnings: [] },
        result: { inserted_contracts: 2, inserted_tenants: 1, inserted_units: 2, match: true, totals: { file: { contracts: 2, area: 300, monthly_rent: 18000 }, system: { contracts: 2, area: 300, monthly_rent: 18000 } } } }) })
    const { w } = await mountApp('/imports')
    await pickFile(w); await settle()
    await w.findAll('.card .btn-p').find((b) => b.text() === '校验')!.trigger('click'); await settle()
    expect(w.text()).toContain('没有错误行，可以导入')
    await w.findAll('.btn-p').find((b) => b.text().startsWith('导入'))!.trigger('click'); await settle()
    expect(dialog.confirm!.message).toContain('确认导入 2 行')
    dialog.confirm!.resolve(true); await settle()
    expect(calls.some((c) => c.path === '/imports/IMP-1/execute')).toBe(true)
    expect(w.text()).toContain('导入完成')
    expect(w.text()).toContain('一致')
    expect(w.text()).toContain('18,000.00')
  })

  it('非管理员：无「导入存量」入口，直接访问显示无权', async () => {
    mockApi({ ...base, 'GET /auth/me': () => ME(['contract.view:full']), 'GET /contracts': () => ({ items: [], total: 0, summary: { by_lc: {} } }),
      'GET /imports': () => new Response(JSON.stringify({ code: 'FORBIDDEN', message: '缺少权限' }), { status: 403 }) })
    const { w } = await mountApp('/contracts')
    expect(w.findAll('.pagehead .btn').some((b) => b.text() === '导入存量')).toBe(false)
    const { w: w2 } = await mountApp('/imports')
    expect(w2.find('.denied').text()).toContain('仅系统管理员')
  })
})

describe('月度对账页', () => {
  const rec = (o: any = {}) => ({ id: 1, month: '2026-10', basis: 'receivable', system_total: 18000, source_total: 18299.5, diff: -299.5, status: '待确认', created_by: 'x', signed_by: null, signed_at: null, created_at: '',
    items: [{ tenant: '甲', system: 100, source: 100.5, diff: -0.5, status: '待确认', note: '' }, { tenant: '乙', system: 0, source: 300, diff: -300, status: '待确认', note: '源表有、系统无' }], ...o })

  it('发起对账（month / basis / file）→ 差异清单；确认须填原因；全部确认后才能签认', async () => {
    let cur = rec()
    const calls = mockApi({ ...base, 'GET /auth/me': () => admin(), 'GET /reconciliations': () => ({ items: [cur] }), 'POST /reconciliations': () => cur,
      'POST /reconciliations/1/items/*': (c) => { const i = Number(c.path.split('/')[4]); cur = rec({ items: cur.items.map((x: any, k: number) => (k === i ? { ...x, status: '已确认', note: c.body.note } : x)) }); return cur },
      'POST /reconciliations/1/sign': () => { cur = rec({ status: '已签认', signed_by: '张', signed_at: 't', items: cur.items }); return cur } })
    const { w } = await mountApp('/ledger/recon')
    await pickFile(w, '源表.csv'); await settle()
    const fd = calls.find((c) => c.method === 'POST' && c.path === '/reconciliations')!.body as FormData
    expect(fd.get('basis')).toBe('receivable')
    expect(fd.get('month')).toMatch(/^\d{4}-\d{2}$/)
    expect(w.text()).toContain('-¥299.50')
    const sign = () => w.findAll('.btn-p').find((b) => b.text() === '签认')!.element as HTMLButtonElement
    expect(sign().disabled).toBe(true)
    // 确认第 1 项：弹层要求原因
    await w.findAll('.lnk').find((l) => l.text() === '确认')!.trigger('click'); await settle()
    expect(dialog.form!.spec.fields[0]).toMatchObject({ key: 'note', required: true })
    const r1 = await dialog.form!.spec.onSubmit!({ note: '源表误差' }); expect(r1).toBeUndefined()
    dialog.form!.resolve({ note: '源表误差' }); await settle()
    await w.findAll('.lnk').find((l) => l.text() === '确认')!.trigger('click'); await settle()
    await dialog.form!.spec.onSubmit!({ note: '系统漏记' }); dialog.form!.resolve({ note: '系统漏记' }); await settle()
    expect(sign().disabled).toBe(false)
    await w.findAll('.btn-p').find((b) => b.text() === '签认')!.trigger('click'); await settle()
    dialog.confirm!.resolve(true); await settle()
    expect(calls.some((c) => c.path === '/reconciliations/1/sign')).toBe(true)
    expect(w.text()).toContain('已签认')
  })

  it('逐分一致：无差异项，提示已自动签认', async () => {
    mockApi({ ...base, 'GET /auth/me': () => admin(), 'GET /reconciliations': () => ({ items: [] }), 'POST /reconciliations': () => rec({ diff: 0, items: [], status: '已签认', signed_by: '张', signed_at: 't' }) })
    const { w } = await mountApp('/ledger/recon')
    await pickFile(w); await settle()
    expect(w.text()).toContain('逐分一致，无差异项')
  })
})
