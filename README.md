# Rental-LCM · 写字楼租赁全生命周期管理系统

新生丽兰园区租赁管理：合同 → 收款 → 房源 → 佣金 → 退租。Web 管理端 + 微信小程序（查看/提醒）。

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
验收记录见 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)。部署见 [docs/DEPLOY.md](docs/DEPLOY.md)；设计决策与**尚未完成的部分**见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。
