import { createApp } from 'vue'
import App from './App.vue'
import './assets/prototype.css'
import { initBinding } from './bind'

// 原型的内联 onclick 依赖全局函数：先加载 legacy.js，再挂载（保证 UI 行为与原型一致）
function loadLegacy(): Promise<void> {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script')
    s.src = `${import.meta.env.BASE_URL}legacy.js`
    s.onload = () => resolve()
    s.onerror = () => reject(new Error('legacy.js load failed'))
    document.body.appendChild(s)
  })
}

createApp(App).mount('#app')
// 组件挂载后再执行：legacy.js 里的事件绑定需要 DOM 已存在
// legacy.js 就绪后再绑定数据（its .sbtn 事件需先存在）
loadLegacy().then(initBinding)
