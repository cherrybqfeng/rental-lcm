import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import { restoreCloudAuth } from './cloudAuth'
import './assets/prototype.css'
import './assets/app.css'

// WorkBuddy 回调必须在路由守卫之前兑换，否则 code 会因跳转而失效。
// 失败不阻断应用启动：云登录只影响附件上云，业务账号登录不受影响。
void restoreCloudAuth().finally(() => {
  createApp(App).use(router).mount('#app')
})
