// 通用表单弹层：渲染、校验、取消路径、扣项行。
import { describe, it, expect, beforeEach } from 'vitest'
import { openForm, validateValues, type FormSpec } from '../bind/form'

const spec: FormSpec = {
  title: '押金结算', sub: '扣项须有依据', submit: '确认结算',
  fields: [
    { key: 'date', label: '验收完成日', type: 'date', required: true, value: '2026-12-04' },
    { key: 'amt', label: '金额', type: 'number', min: 0, value: '0' },
    { key: 'kind', label: '类型', type: 'select', value: 'b', options: [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }] },
  ],
  rows: { key: 'items', title: '扣项', requiredWhenUsed: ['basis'], columns: [{ key: 'item', label: '项目' }, { key: 'amount', label: '金额', type: 'number' }, { key: 'basis', label: '依据' }] },
}
const mask = () => document.querySelector('.modal-mask') as HTMLElement
const inputs = () => Array.from(mask().querySelectorAll<HTMLInputElement | HTMLSelectElement>('.f-grid input, .f-grid select'))
const click = (sel: string) => (mask().querySelector(sel) as HTMLElement).click()

describe('校验', () => {
  it('必填 / 日期 / 数字 / 最小值', () => {
    expect(validateValues(spec, { date: '', amt: '0' })).toBe('请填写「验收完成日」')
    expect(validateValues(spec, { date: '2026/12/04', amt: '0' })).toBe('「验收完成日」格式须为 YYYY-MM-DD')
    expect(validateValues(spec, { date: '2026-13-45', amt: '0' })).toBe('「验收完成日」格式须为 YYYY-MM-DD')
    expect(validateValues(spec, { date: '2026-12-04', amt: 'x' })).toBe('「金额」须为数字')
    expect(validateValues(spec, { date: '2026-12-04', amt: '-1' })).toBe('「金额」不得小于 0')
    expect(validateValues(spec, { date: '2026-12-04', amt: '5', items: [] })).toBeNull()
  })
  it('扣项行：填了任一格则「依据」必填；整行空忽略', () => {
    const base = { date: '2026-12-04', amt: '0' }
    expect(validateValues(spec, { ...base, items: [{ item: '清洁', amount: '', basis: '' }] })).toBe('扣项第 1 行：请填写「依据」')
    expect(validateValues(spec, { ...base, items: [{ item: '', amount: '', basis: '' }] })).toBeNull()
    expect(validateValues(spec, { ...base, items: [{ item: '清洁', amount: 'abc', basis: 'B1' }] })).toBe('扣项第 1 行：「金额」须为数字')
  })
})

describe('弹层', () => {
  beforeEach(() => { document.body.innerHTML = '' })

  it('渲染：标题、预填值、下拉、必填星号；复用原型弹层样式类', () => {
    void openForm(spec)
    expect(mask().classList.contains('on')).toBe(true)
    expect(mask().querySelector('.m-head .t')!.textContent).toBe('押金结算')
    const [date, amt, kind] = inputs()
    expect([date.value, amt.value, kind.value]).toEqual(['2026-12-04', '0', 'b'])
    expect(mask().querySelector('.req')).not.toBeNull()
    expect(mask().querySelector('.m-foot .btn-p')!.textContent).toBe('确认结算')
  })

  it('校验不过：不关闭，就地显示错误；改正后返回值', async () => {
    const p = openForm(spec)
    const [date] = inputs()
    date.value = ''
    click('.m-foot .btn-p')
    expect(mask()).not.toBeNull()
    expect(mask().textContent).toContain('请填写「验收完成日」')
    date.value = '2026-12-05'
    click('.m-foot .btn-p')
    expect(await p).toMatchObject({ date: '2026-12-05', amt: '0', kind: 'b', items: [] })
    expect(document.querySelector('.modal-mask')).toBeNull()
  })

  it('扣项行：添加 / 填写 / 删除；返回非空行', async () => {
    const p = openForm(spec)
    click('.lnk') // ＋ 添加一行
    click('.lnk')
    const rows = mask().querySelectorAll('.f-grid')
    expect(rows.length).toBe(3) // 主表单 + 2 行
    const cells = (r: Element) => Array.from(r.querySelectorAll<HTMLInputElement>('input'))
    const [c1, c2] = [cells(rows[1]), cells(rows[2])]
    c1[0].value = '清洁费'; c1[1].value = '200'; c1[2].value = 'BL-1'
    ;(rows[2].querySelector('.x') as HTMLElement).click() // 删除空行
    expect(mask().querySelectorAll('.f-grid').length).toBe(2)
    expect(c2.length).toBe(3)
    click('.m-foot .btn-p')
    expect((await p)!.items).toEqual([{ item: '清洁费', amount: '200', basis: 'BL-1' }])
  })

  it('扣项缺依据被拦', async () => {
    const p = openForm(spec)
    click('.lnk')
    mask().querySelectorAll('.f-grid')[1].querySelectorAll('input')[0].value = '清洁费'
    click('.m-foot .btn-p')
    expect(mask().textContent).toContain('扣项第 1 行：请填写「依据」')
    click('.m-foot .btn-o')
    expect(await p).toBeNull()
  })

  it('取消路径：✕ / 取消 / 点遮罩 / Esc 都返回 null 并移除弹层', async () => {
    for (const how of ['x', 'cancel', 'mask', 'esc']) {
      const p = openForm(spec)
      if (how === 'x') click('.m-head .x')
      else if (how === 'cancel') click('.m-foot .btn-o')
      else if (how === 'mask') mask().dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
      else document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
      expect(await p).toBeNull()
      expect(document.querySelector('.modal-mask')).toBeNull()
    }
  })

  it('Enter 提交；输入内容按文本处理（不解析 HTML）', async () => {
    const p = openForm({ title: 't', fields: [{ key: 'r', label: '原因', required: true, value: '<img src=x onerror=1>' }] })
    expect(mask().querySelector('img')).toBeNull()
    inputs()[0].dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }))
    expect(await p).toEqual({ r: '<img src=x onerror=1>' })
  })
})
