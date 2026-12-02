# Rental-LCM · 写字楼租赁全生命周期管理系统

新生丽兰园区租赁管理：合同 → 收款 → 房源 → 佣金 → 退租。Web 管理端 + 微信小程序（查看/提醒）。

| 层 | 技术 |
|---|---|
| 前端 | Vue 3 + Vite + TypeScript（UI 逐字取自高保真原型） |
| 后端 | Python 3.12 · Django 5 · DRF（REST，OpenAPI 见 `docs/spec/openapi.yaml`） |
| 数据 | MySQL 8（关系/事务）+ MongoDB（合同扫描件） |
| 部署 | Docker Compose · NAS 内网 · Cloudflare Tunnel（公网网关） |

```
frontend/   Vue 前端；screens/ 由原型自动拆分，src/__tests__/fidelity.test.ts 保证与原型一致
backend/    Django：domain/（租金/佣金/结算/提醒/状态机 纯函数引擎）、apps/（accounts / core / lcm）
deploy/     三套环境的 Compose、备份、部署脚本、env 模板
docs/       DEPLOY.md（部署手册）· ARCHITECTURE.md（决策与已知缺口）· spec/（原型与 OpenAPI 原件）
```

## 快速验证
```powershell
cd backend;  python -m venv .venv; .venv\Scripts\pip install -r requirements\test.txt; .venv\Scripts\python -m pytest
cd frontend; npm ci; npm test; npm run build
```
部署见 [docs/DEPLOY.md](docs/DEPLOY.md)；设计决策与**尚未完成的部分**见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。
