# Rental-LCM 项目分析报告

## 一、项目概览

**Rental-LCM**（写字楼租赁全生命周期管理系统）是一个覆盖合同→收款→房源→佣金→退租全流程的 Web 管理端，配有微信小程序（查看/提醒）。

| 维度 | 详情 |
|---|---|
| 项目路径 | `rental-lcm/` |
| 前端代码 | ~3,936 行（Vue 3 + TypeScript） |
| 后端代码 | ~5,681 行（Python + Django） |
| 前端页面 | 15+ 页面（登录、概览、合同、退租、台账、佣金等） |
| 后端接口 | 60+ REST API 路由 |
| 测试覆盖 | 前端 49 项 + 后端 61 项 |

## 二、技术栈

| 层 | 技术 |
|---|---|
| 前端 | Vue 3 + Vite + TypeScript（哈希路由） |
| 后端 | Python 3.12 · Django 5 · DRF |
| 数据库 | MySQL 8（生产）/ SQLite（本地调试） |
| 文档存储 | MongoDB（生产）/ mongomock（本地调试） |
| 认证 | Bearer Token + RBAC 五角色 |

## 三、本地模式可行性（关键发现）

项目 **已内置本地调试模式**，无需 Docker：

```powershell
# backend/config/settings/local.py 已配置：
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "local.sqlite3"}}
MONGO_URL = "mongomock://localhost"
```

这意味着：
- **MySQL 可以完全去掉** → SQLite 文件数据库，无需安装
- **MongoDB 可以完全去掉** → mongomock 内存模拟，重启清空（合同扫描件功能会丢失，但系统其余功能正常）
- **前端使用哈希路由** → Django 只需在 `/` 返回 `index.html`，无需 URL 重写

## 四、Windows 本地版打包方案

### 架构设计

```
┌─────────────────────────────────────────────────────┐
│  rental-lcm-portable.exe                            │
│                                                     │
│  ┌─────────────┐  ┌──────────────────────────────┐  │
│  │ PyInstaller │  │  前端静态文件 (dist/)         │  │
│  │ 打包的 Python│  │  index.html + JS + CSS       │  │
│  │ 运行时      │  └──────────────────────────────┘  │
│  │             │                                    │
│  │  ┌───────┐ │  ┌──────────────────────────────┐  │
│  │  │Django │ │  │  SQLite 数据库               │  │
│  │  │5 + DRF│ │  │  local.sqlite3               │  │
│  │  └──┬────┘ │  └──────────────────────────────┘  │
│  │     │      │                                    │
│  │  ┌───────┐ │  ┌──────────────────────────────┐  │
│  │  │Waitress│ │  │  mongomock (内存)            │  │
│  │  │WSGI   │ │  │  文档上传重启即清             │  │
│  │  └───────┘ │  └──────────────────────────────┘  │
│  └─────────────┘                                    │
│                                                     │
│  启动流程：                                         │
│  1. 初始化 SQLite 数据库（migrate + seed_rbac）     │
│  2. 启动 Waitress 服务 (127.0.0.1:8000)            │
│  3. 自动打开浏览器访问 http://127.0.0.1:8000        │
└─────────────────────────────────────────────────────┘
```

### 所需修改

| 文件 | 修改内容 |
|---|---|
| `backend/config/settings/standalone.py` | 新建：SQLite + mongomock + whitenoise 静态文件服务 |
| `backend/standalone_launcher.py` | 新建：一键启动脚本（迁移→启动→开浏览器） |
| `backend/config/urls.py` | 新增：`/` 路由返回 Vue SPA 的 index.html |
| `build_exe.ps1` | 新建：Windows 构建脚本 |
| `build_exe.spec` | 新建：PyInstaller 配置 |

### 关键技术决策

| 决策 | 选择 | 理由 |
|---|---|---|
| WSGI 服务器 | **Waitress** | 纯 Python，无 C 编译依赖，Windows 友好 |
| 静态文件服务 | **Whitenoise** | Django 内置支持，无需 Nginx |
| 数据库 | **SQLite** | 单文件，无需安装服务 |
| 文档存储 | **mongomock** | 内存模拟，重启清空（可接受） |
| 打包工具 | **PyInstaller** | 单文件 exe，Windows 生态成熟 |

### 注意事项

1. **PyInstaller 体积**：预计最终 exe 约 80-120MB（含 Python 运行时 + Django + 所有依赖）
2. **mongomock 限制**：合同扫描件等文档上传功能重启后丢失（仅元数据保留）
3. **首次启动慢**：PyInstaller 单文件模式首次启动需解压，约 5-10 秒
4. **杀毒软件**：PyInstaller 打包的 exe 可能被 Windows Defender 误报（代码签名可解决）
