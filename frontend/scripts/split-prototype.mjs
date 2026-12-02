// 将高保真原型 HTML 按画面逐字拆成 Vue 组件，保证 UI 与原型完全一致。
// 用法：node scripts/split-prototype.mjs ../docs/spec/prototype.html
import fs from 'node:fs'
import path from 'node:path'

const src = process.argv[2] || '../docs/spec/prototype.html'
const html = fs.readFileSync(src, 'utf8')
const out = path.resolve('src')
fs.mkdirSync(path.join(out, 'screens'), { recursive: true })
fs.mkdirSync(path.resolve('public'), { recursive: true })

// 1) CSS：所有 <style> 合并
const css = [...html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n')
fs.writeFileSync(path.join(out, 'assets', 'prototype.css'), css)

// 2) JS：所有内联 <script> 合并为全局脚本（原型的内联 onclick 依赖全局函数）
const js = [...html.matchAll(/<script(?![^>]*src=)[^>]*>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1])
  .join('\n;\n')
fs.writeFileSync(path.resolve('public', 'legacy.js'), js)

// 3) 画面：<section class="screen" id="sc-xxx"> ... </section>
const names = {
  login: 'Login', contracts: 'Contracts', detail: 'ContractDetail', wizard: 'ContractWizard',
  tenant: 'Tenants', ledger: 'Ledger', matrix: 'Matrix', agent: 'Agents',
  commission: 'Commission', exit: 'Exit', reminder: 'Reminders', roles: 'Admin',
  'mp-home': 'MpHome', 'mp-contract': 'MpContract',
}
const screens = []
const re = /<section class="screen[^"]*" id="sc-([^"]+)">[\s\S]*?\n<\/section>/g
for (const m of html.matchAll(re)) {
  const id = m[1]
  const name = names[id]
  if (!name) throw new Error('unmapped screen ' + id)
  // v-pre：原型里可能出现 {{ }} 等，保证 Vue 不编译、逐字输出
  const body = m[0].replace('<section ', '<section v-pre ')
  fs.writeFileSync(path.join(out, 'screens', `${name}.vue`), `<template>\n${body}\n</template>\n`)
  screens.push({ id, name })
}

// 4) 弹窗
const firstModal = html.indexOf('<div class="modal-mask"')
const firstScript = html.indexOf('<script', firstModal)
// 原型在弹窗之后自带 </div><!-- /stage -->，App.vue 已自行闭合 stage，需去掉
const modals = html.slice(firstModal, firstScript).replace(/<\/div><!-- \/stage -->\s*$/, '').trim()
// 弹窗是多个并列根节点，用 v-pre 包一层不改变布局的容器
fs.writeFileSync(
  path.join(out, 'screens', 'Modals.vue'),
  `<template>\n<div v-pre style="display:contents">\n${modals}\n</div>\n</template>\n`,
)

// 5) 顶部切换条（原型自带）
const sb = html.match(/<div class="switchbar">[\s\S]*?<\/div>\s*(?=<div class="stage">)/)
if (!sb) throw new Error('switchbar not found')
fs.writeFileSync(
  path.join(out, 'screens', 'SwitchBar.vue'),
  `<template>\n${sb[0].replace('<div class="switchbar">', '<div v-pre class="switchbar">').trim()}\n</template>\n`,
)

fs.writeFileSync(path.join(out, 'screens', 'index.json'), JSON.stringify(screens, null, 2))
console.log(`screens=${screens.length}`, screens.map((s) => s.name).join(','))
