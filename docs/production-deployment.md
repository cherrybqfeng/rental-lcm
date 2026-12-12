# rental-lcm 生产环境配置文档

> 本文档说明生产环境的架构、部署步骤、环境变量、运维与故障排查。

---

## 1. 架构总览

### 1.1 网络拓扑

```
互联网 → Cloudflare Tunnel → cloudflared → web → backend → mysql/mongo
```

- 对外唯一入口：Cloudflare Tunnel
- TLS 在 Cloudflare 边缘终止，源站不暴露任何端口
- 所有服务运行在内部 Docker 网络 `app` 中

### 1.2 服务清单

| 服务 | 镜像 | 说明 |
|------|------|------|
| `mysql` | `mysql:8.4` | 关系型数据库，数据持久化到 NAS |
| `mongo` | `mongo:7` | 文档库（合同扫描件 / 留痕附件），开启认证 |
| `backend` | 自定义镜像 | Django + Gunicorn，3 个 worker |
| `scheduler` | 自定义镜像 | 每日 08:00 提醒扫描（时区 Asia/Shanghai） |
| `web` | 自定义镜像 | 前端静态资源 |
| `cloudflared` | `cloudflare/cloudflared:2024.12.2` | Cloudflare Tunnel 出站代理 |
| `backup` | 自定义镜像 | 自动备份，保留最近 100 份，邮件通知 |

---

## 2. 前置条件

### 2.1 基础设施

- NAS 或 Linux 服务器，已安装 Docker Compose
- 域名并已接入 Cloudflare
- 已创建 Cloudflare Tunnel，获得 `TUNNEL_TOKEN`

### 2.2 镜像仓库

- 准备容器镜像仓库（如 Docker Hub、阿里云镜像服务等）
- 确保部署机可访问镜像仓库

### 2.3 目录规划

建议在 NAS 上创建以下目录结构：

```
/data/rental-lcm/
├── mysql/          # MySQL 数据持久化
├── mongo/          # MongoDB 数据持久化
├── backups/        # 自动备份目录
├── env/
│   └── prod.env    # 生产环境变量
└── deploy/
    └── docker-compose.prod.yml
```

---

## 3. 环境变量配置

生产环境变量文件：`env/prod.env`

### 3.1 数据库配置

```bash
# MySQL
MYSQL_DB=rental_lcm
MYSQL_USER=rental
MYSQL_PASSWORD=<强密码>
MYSQL_ROOT_PASSWORD=<强密码>

# MongoDB
MONGO_USER=<用户名>
MONGO_PASSWORD=<强密码>
```

### 3.2 Django 配置

```bash
# Django 密钥（务必使用强随机字符串）
DJANGO_SECRET_KEY=<随机生成32位以上密钥>

# 允许访问的域名（多个用逗号分隔）
DJANGO_ALLOWED_HOSTS=your-domain.com,web

# 公网域名（用于 Cloudflare Tunnel）
PUBLIC_HOST=your-domain.com
```

### 3.3 镜像与仓库

```bash
# 镜像仓库地址
REGISTRY=registry.example.com
# 镜像标签
IMAGE_TAG=latest
```

### 3.4 Cloudflare Tunnel

```bash
# 在 Cloudflare Zero Trust 控制台创建 Tunnel 后获取
CLOUDFLARE_TUNNEL_TOKEN=<tunnel-token>
```

### 3.5 备份配置

```bash
# 备份文件存储目录（宿主机路径）
BACKUP_DIR=/data/rental-lcm/backups

# 数据持久化目录
DATA_DIR=/data/rental-lcm

# 备份完成通知邮箱
BACKUP_AGE_RECIPIENT=admin@example.com
```

---

## 4. 部署步骤

### 4.1 构建镜像

```bash
# 进入项目根目录
cd /path/to/rental-lcm-main

# 构建后端镜像
docker build -t ${REGISTRY}/rental-lcm-backend:${IMAGE_TAG} -f backend/Dockerfile .

# 构建前端镜像
docker build -t ${REGISTRY}/rental-lcm-web:${IMAGE_TAG} -f frontend/Dockerfile .
```

### 4.2 推送镜像

```bash
docker push ${REGISTRY}/rental-lcm-backend:${IMAGE_TAG}
docker push ${REGISTRY}/rental-lcm-web:${IMAGE_TAG}
```

### 4.3 启动服务

```bash
# 首次部署
docker compose --env-file env/prod.env -f deploy/docker-compose.prod.yml up -d

# 查看日志
docker compose -f deploy/docker-compose.prod.yml logs -f

# 查看服务状态
docker compose -f deploy/docker-compose.prod.yml ps
```

### 4.4 数据库迁移

生产环境不在容器启动时自动迁移，需手动执行：

```bash
docker compose -f deploy/docker-compose.prod.yml exec backend python manage.py migrate
```

### 4.5 初始化数据

```bash
# 初始化 RBAC 权限和系统管理员
docker compose -f deploy/docker-compose.prod.yml exec backend python manage.py seed_rbac --admin

# 设置环境变量
export ADMIN_USERNAME=admin
export ADMIN_INITIAL_PASSWORD=<初始密码>
docker compose -f deploy/docker-compose.prod.yml exec backend python manage.py seed_rbac --admin
```

---

## 5. 服务配置详解

### 5.1 MySQL

```yaml
image: mysql:8.4
command:
  - "--character-set-server=utf8mb4"
  - "--collation-server=utf8mb4_0900_ai_ci"
  - "--log-bin=mysql-bin"
  - "--binlog-expire-logs-seconds=1209600"
```

- 字符集：`utf8mb4`
- 排序规则：`utf8mb4_0900_ai_ci`
- 二进制日志保留：14 天
- 数据卷：`${DATA_DIR}/mysql:/var/lib/mysql`

### 5.2 MongoDB

```yaml
image: mongo:7
command: ["--auth"]
```

- 开启认证
- 数据卷：`${DATA_DIR}/mongo:/data/db`

### 5.3 Backend

```yaml
image: ${REGISTRY}/rental-lcm-backend:${IMAGE_TAG}
environment:
  DJANGO_SETTINGS_MODULE: config.settings.prod
  DJANGO_SECRET_KEY: ${DJANGO_SECRET_KEY}
  DJANGO_ALLOWED_HOSTS: ${PUBLIC_HOST},web
  MYSQL_HOST: mysql
  MYSQL_DB: ${MYSQL_DB}
  MYSQL_USER: ${MYSQL_USER}
  MYSQL_PASSWORD: ${MYSQL_PASSWORD}
  MONGO_URL: mongodb://${MONGO_USER}:${MONGO_PASSWORD}@mongo:27017/?authSource=admin
  SESSION_TTL_HOURS: "12"
```

- 使用 Gunicorn 运行，3 个 worker
- 健康检查：`/api/v1/healthz`

### 5.4 Scheduler

```yaml
command: ["python", "manage.py", "run_reminder_scan", "--loop"]
environment:
  TZ: Asia/Shanghai
```

- 每日 08:00 自动扫描提醒
- 时区设置为 Asia/Shanghai

### 5.5 Web

```yaml
image: ${REGISTRY}/rental-lcm-web:${IMAGE_TAG}
```

- 前端静态资源
- 不发布端口，仅内部访问

### 5.6 Cloudflare Tunnel

```yaml
image: cloudflare/cloudflared:2024.12.2
command: ["tunnel", "--no-autoupdate", "run"]
environment:
  TUNNEL_TOKEN: ${CLOUDFLARE_TUNNEL_TOKEN}
```

- 对外唯一入口
- 依赖 `web` 服务

### 5.7 Backup

```yaml
build: ./backup
environment:
  TZ: Asia/Shanghai
  MYSQL_HOST: mysql
  MYSQL_DB: ${MYSQL_DB}
  MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
  MONGO_URL: mongodb://${MONGO_USER}:${MONGO_PASSWORD}@mongo:27017/?authSource=admin
  BACKUP_RETAIN: "100"
  BACKUP_AGE_RECIPIENT: ${BACKUP_AGE_RECIPIENT}
volumes:
  - ${BACKUP_DIR}:/backups
```

- 保留最近 100 份备份
- 备份完成邮件通知

---

## 6. 生产环境安全配置

### 6.1 Django 安全设置

```python
# config/settings/prod.py

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")  # 必填，无默认值

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = False  # 由 Cloudflare 强制 HTTPS
SECURE_HSTS_SECONDS = 31536000
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_COOKIE_SECURE = True
```

### 6.2 网络隔离

- 所有服务运行在 Docker 内部网络 `app` 中
- 不发布任何宿主机端口
- 仅 Cloudflare Tunnel 可访问

### 6.3 数据库安全

- MySQL：使用专用用户，最小权限原则
- MongoDB：开启认证，使用专用用户
- 定期备份并验证备份可恢复

### 6.4 密码策略

- 生产环境使用 BCrypt 哈希
- 会话 TTL：12 小时
- 登录失败 5 次锁定 15 分钟
- 支持双因素认证（MFA）

---

## 7. 运维与监控

### 7.1 日常运维命令

```bash
# 查看服务状态
docker compose -f deploy/docker-compose.prod.yml ps

# 查看 backend 日志
docker compose -f deploy/docker-compose.prod.yml logs -f backend

# 重启单个服务
docker compose -f deploy/docker-compose.prod.yml restart backend

# 更新镜像后重新部署
docker compose -f deploy/docker-compose.prod.yml up -d --force-recreate
```

### 7.2 健康检查

Backend 容器提供健康检查端点：

```bash
curl -f http://127.0.0.1:8000/api/v1/healthz
```

### 7.3 数据库备份

备份容器自动执行备份，备份文件存储在 `${BACKUP_DIR}`：

```bash
# 手动触发备份
docker compose -f deploy/docker-compose.prod.yml exec backup /backup.sh
```

### 7.4 日志管理

建议配置 Docker 日志驱动：

```yaml
# docker-compose.prod.yml
services:
  backend:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

---

## 8. 备份与恢复

### 8.1 备份内容

- MySQL 全量备份
- MongoDB 全量备份
- 备份文件命名：`backup_<timestamp>.sql.gz` / `backup_<timestamp>.mongo.gz`

### 8.2 恢复步骤

```bash
# 1. 停止 backend 和 scheduler
docker compose -f deploy/docker-compose.prod.yml stop backend scheduler

# 2. 恢复 MySQL
gunzip < backup_mysql.sql.gz | docker compose -f deploy/docker-compose.prod.yml exec -T mysql mysql -u root -p${MYSQL_ROOT_PASSWORD} ${MYSQL_DB}

# 3. 恢复 MongoDB
docker compose -f deploy/docker-compose.prod.yml exec -T mongo mongorestore --gzip --archive=< backup_mongo.gz

# 4. 启动服务
docker compose -f deploy/docker-compose.prod.yml start backend scheduler
```

---

## 9. 升级部署

### 9.1 滚动升级步骤

```bash
# 1. 构建并推送新镜像
docker build -t ${REGISTRY}/rental-lcm-backend:${IMAGE_TAG} .
docker push ${REGISTRY}/rental-lcm-backend:${IMAGE_TAG}

# 2. 执行数据库迁移
docker compose -f deploy/docker-compose.prod.yml exec backend python manage.py migrate

# 3. 重新创建并启动服务
docker compose -f deploy/docker-compose.prod.yml up -d --force-recreate

# 4. 验证服务健康
docker compose -f deploy/docker-compose.prod.yml ps
docker compose -f deploy/docker-compose.prod.yml logs -f backend
```

### 9.2 回滚方案

```bash
# 使用上一个稳定镜像版本
IMAGE_TAG=<previous-version> docker compose -f deploy/docker-compose.prod.yml up -d --force-recreate
```

---

## 10. 故障排查

### 10.1 常见问题

| 问题 | 排查命令 | 解决方案 |
|------|---------|---------|
| 服务无法启动 | `docker compose logs backend` | 检查环境变量、数据库连接 |
| 数据库连接失败 | `docker compose exec backend python manage.py dbshell` | 检查 MySQL 容器状态、网络 |
| 前端 502 | `docker compose logs web` | 检查前端镜像是否正确构建 |
| 备份失败 | `docker compose logs backup` | 检查备份目录权限、磁盘空间 |
| Tunnel 断开 | `docker compose logs cloudflared` | 检查 TUNNEL_TOKEN 有效性 |

### 10.2 调试命令

```bash
# 进入 backend 容器调试
docker compose -f deploy/docker-compose.prod.yml exec backend bash

# 查看 MySQL 日志
docker compose -f deploy/docker-compose.prod.yml logs mysql

# 查看 MongoDB 日志
docker compose -f deploy/docker-compose.prod.yml logs mongo

# 检查容器资源使用
docker stats
```

---

## 11. 环境变量速查表

| 变量 | 说明 | 必填 | 示例 |
|------|------|------|------|
| `MYSQL_DB` | 数据库名 | 是 | `rental_lcm` |
| `MYSQL_USER` | 数据库用户 | 是 | `rental` |
| `MYSQL_PASSWORD` | 数据库密码 | 是 | `StrongPass123` |
| `MYSQL_ROOT_PASSWORD` | 数据库 root 密码 | 是 | `RootStrongPass123` |
| `MONGO_USER` | MongoDB 用户 | 是 | `rental` |
| `MONGO_PASSWORD` | MongoDB 密码 | 是 | `MongoStrongPass123` |
| `DJANGO_SECRET_KEY` | Django 密钥 | 是 | 随机 32+ 位字符串 |
| `DJANGO_ALLOWED_HOSTS` | 允许访问的域名 | 是 | `your-domain.com,web` |
| `PUBLIC_HOST` | 公网域名 | 是 | `your-domain.com` |
| `REGISTRY` | 镜像仓库地址 | 是 | `registry.example.com` |
| `IMAGE_TAG` | 镜像标签 | 是 | `latest` |
| `CLOUDFLARE_TUNNEL_TOKEN` | Cloudflare Tunnel 令牌 | 是 | `eyJhbG...` |
| `BACKUP_DIR` | 备份目录 | 是 | `/data/rental-lcm/backups` |
| `DATA_DIR` | 数据持久化目录 | 是 | `/data/rental-lcm` |
| `BACKUP_AGE_RECIPIENT` | 备份通知邮箱 | 否 | `admin@example.com` |
| `SESSION_TTL_HOURS` | 会话有效期（小时） | 否 | `12` |

---

## 12. 联系与支持

- 项目路径：`/Users/chiyuanwu/Downloads/rental-lcm-main`
- 部署目录：`deploy/`
- 环境变量模板：`env/prod.env`
- 备份脚本：`deploy/backup/`
