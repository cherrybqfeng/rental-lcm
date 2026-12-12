# Rental-LCM · 写字楼租赁全生命周期管理系统

园区租赁管理：合同 → 收款 → 房源 → 佣金 → 退租。Web 管理端 + 微信小程序（查看/提醒）。

| 层 | 技术 |
|---|---|
| 前端 | Vue 3 + Vite + TypeScript（样式沿用高保真原型的组件类；页面为真实可交互的 Web 应用） |
| 后端 | Python 3.12 · Django 5 · DRF（REST，OpenAPI 见 `docs/spec/openapi.yaml`） |
| 数据 | MySQL 8（关系/事务）+ MongoDB（合同扫描件） |
| 部署 | Docker Compose · NAS 内网 · Cloudflare Tunnel（公网网关） |

```
frontend/   Vue 3 单页应用：pages/（各页面）· components/（弹层等）· lib/（纯函数）· stores/ · router.ts（哈希路由 + 登录守卫）
backend/    Django：domain/（租金/佣金/结算/提醒/状态机 纯函数引擎）、apps/（accounts / core / lcm）
deploy/     三套环境的 Compose、备份、部署脚本、env 模板
docs/       DEPLOY.md（部署手册）· ARCHITECTURE.md（决策与已知缺口）· spec/（原型与 OpenAPI 原件）
```

## 快速验证
```powershell
cd backend;  python -m venv .venv; .venv\Scripts\pip install -r requirements\test.txt; .venv\Scripts\python -m pytest
cd frontend; npm ci; npm test; npm run build
```
本机联调（无 Docker：SQLite + mongomock）：
```powershell
cd backend; $env:DJANGO_SETTINGS_MODULE='config.settings.local'
.venv\Scripts\python manage.py migrate
$env:ADMIN_USERNAME='admin'; $env:ADMIN_INITIAL_PASSWORD='<自拟>'; .venv\Scripts\python manage.py seed_rbac --admin
.venv\Scripts\python manage.py seed_demo      # 仅 DEBUG；演示数据
.venv\Scripts\python manage.py runserver 127.0.0.1:8000   # 另开终端：cd frontend; npm run dev
```
## 企业微信单点登录与提醒推送（自建应用）
配置 `WECOM_CORP_ID / WECOM_AGENT_ID / WECOM_SECRET / WECOM_REDIRECT_URI` 后，登录页出现「企业微信登录」；企微工作台也可直接访问 `/api/v1/auth/wecom/authorize`。首次使用需绑定成员：`python manage.py wecom_bind <企微userid> <本地username>`（或设 `WECOM_AUTO_BIND=1` 自动建号）。

设 `WECOM_PUSH_ENABLED=1` 后，每日提醒按规则角色推送到企微应用消息，卡片链接经 SSO 静默授权直达提醒页；投递台账与失败重投见 [docs/DEPLOY.md](docs/DEPLOY.md) §2.0 第 6–8 条。

设 `WECOM_DIRECTORY_SYNC=1` 后定时同步企微通讯录可见范围内的成员：绑定/调岗/离职停用与误停保护见 [docs/DEPLOY.md](docs/DEPLOY.md) §2.0 第 10–12 条。

验收记录见 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)。部署见 [docs/DEPLOY.md](docs/DEPLOY.md)；设计决策与**尚未完成的部分**见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。
