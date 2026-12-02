// 一致性测试：Vue 渲染出的每个画面/弹窗 DOM，必须与高保真原型结构逐节点一致。
// 用规范化序列化比较：属性排序、style 经 CSSOM 规范化、忽略注释与空白差异。
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import fs from 'node:fs'
import path from 'node:path'
import App from '../App.vue'

const protoHtml = fs.readFileSync(path.resolve(__dirname, '../../../docs/spec/prototype.html'), 'utf8')

function canon(node: Node): string {
  if (node.nodeType === Node.TEXT_NODE) {
    const t = (node.textContent || '').replace(/\s+/g, ' ')
    return t.trim() === '' ? '' : t
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return ''
  const el = node as HTMLElement
  const attrs = Array.from(el.attributes)
    .map((a) => {
      let v = a.value
      if (a.name === 'style') {
        const probe = document.createElement('i')
        probe.style.cssText = v
        v = probe.style.cssText
      }
      return `${a.name}="${v}"`
    })
    .sort()
    .join(' ')
  const kids = Array.from(el.childNodes).map(canon).join('')
  return `<${el.tagName.toLowerCase()} ${attrs}>${kids}</${el.tagName.toLowerCase()}>`
}

function collect(root: ParentNode): Record<string, string> {
  const out: Record<string, string> = {}
  root.querySelectorAll('section.screen').forEach((e) => (out[e.id] = canon(e)))
  root.querySelectorAll('.modal-mask').forEach((e) => (out[e.id] = canon(e)))
  const sb = root.querySelector('.switchbar')
  if (sb) out['switchbar'] = canon(sb)
  return out
}

describe('UI 与原型一致', () => {
  const doc = new DOMParser().parseFromString(protoHtml, 'text/html')
  const expected = collect(doc)
  const wrapper = mount(App, { attachTo: document.body })
  const actual = collect(wrapper.element.parentElement as HTMLElement)

  it('画面与弹窗数量一致', () => {
    expect(Object.keys(actual).sort()).toEqual(Object.keys(expected).sort())
    expect(Object.keys(expected).length).toBe(14 + 7 + 1)
  })
  for (const id of Object.keys(expected)) {
    it(`${id} 一致`, () => {
      expect(actual[id]).toBe(expected[id])
    })
  }
})
