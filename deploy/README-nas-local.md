# NAS 本地部署指南

## 前提条件

- NAS 已安装 Docker 和 Docker Compose（如群晖 Container Manager、威联通 Container Station）
- 已知 NAS 的局域网 IP
- 可通过 SSH 或文件管理器访问 NAS

---

## 快速部署（推荐）

### 步骤 1：上传代码到 NAS

将整个 `rental-lcm-main` 文件夹上传到 NAS 的共享目录，例如：

```
/volume1/docker/rental-lcm/
├── data/
├── deploy/
├── backend/
├── frontend/
└── docs/
```

**方式一：通过 SSH 上传**
```bash
# 在 Mac 上执行
scp -r /Users/chiyuanwu/Downloads/rental-lcm-main admin@<NAS_IP>:/volume1/docker/rental-lcm/
```

**方式二：通过群晖文件管理器上传**
- 打开 File Station，将项目文件夹上传到共享文件夹

---

### 步骤 2：SSH 登录 NAS

```bash
ssh admin@<NAS_IP>
cd /volume1/docker/rental-lcm
```

---

### 步骤 3：一键部署

```bash
cd deploy
chmod +x nas-local-deploy.sh
./nas-local-deploy.sh
```

脚本会自动完成：
1. 检查 Docker 环境
2. 创建数据目录
3. 生成 Django 密钥
4. 构建 Docker 镜像
5. 启动所有服务
6. 等待数据库就绪
7. 执行数据库迁移
8. 创建管理员账号

---

### 步骤 4：访问系统

部署完成后，在浏览器中访问：

```
http://<NAS_IP>:80
```

**默认管理员账号：**
- 用户名：`admin`
- 密码：`CHANGE_ME_ADMIN_PASS`

---

## 手动部署（适合自定义配置）

如果一键部署遇到问题，可以分步手动执行：

### 1. 创建目录

```bash
mkdir -p /volume1/docker/rental-lcm/{data/mysql,data/mongo,backups,logs}
cd /volume1/docker/rental-lcm
```

### 2. 创建环境变量文件

```bash
cat > deploy/.env.local << 'EOF'
DJANGO_SECRET_KEY=your-secret-key-here
ADMIN_USERNAME=admin
ADMIN_INITIAL_PASSWORD=CHANGE_ME_ADMIN_PASS
MYSQL_DB=rental_lcm
MYSQL_USER=rental
MYSQL_PASSWORD=CHANGE_ME_MYSQL_PASS
MYSQL_ROOT_PASSWORD=CHANGE_ME_ROOT_PASS
MONGO_USER=rental
MONGO_PASSWORD=CHANGE_ME_MYSQL_PASS
EOF
```

### 3. 构建镜像

```bash
cd /volume1/docker/rental-lcm/deploy
docker-compose -f docker-compose.nas-local.yml build --no-cache
```

### 4. 启动服务

```bash
docker-compose -f docker-compose.nas-local.yml up -d
```

### 5. 执行迁移

```bash
docker-compose -f docker-compose.nas-local.yml exec backend python manage.py migrate --noinput
```

### 6. 创建管理员

```bash
docker-compose -f docker-compose.nas-local.yml exec backend python manage.py shell -c "
from apps.accounts.models import User, Role
import os

role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(name='系统管理员', is_system=True)

u = User.objects.filter(username='admin').first()
if not u:
    u = User(username='admin', name='管理员', status='启用', main_role=role)

u.set_password('CHANGE_ME_ADMIN_PASS')
u.status = '启用'
u.must_change_password = False
u.save()
print('管理员创建完成')
"
```

---

## 配置文件说明

### docker-compose.nas-local.yml

| 服务 | 端口映射 | 说明 |
|------|---------|------|
| mysql | 3306 | 数据库（如需限制局域网访问，可去掉端口映射） |
| mongo | 27017 | 文档库（如需限制局域网访问，可去掉端口映射） |
| backend | 8000 | API 服务 |
| web | 80 | Web 界面 |
| scheduler | - | 定时任务容器 |
| backup | - | 自动备份容器 |

**数据库端口限制访问（可选）：**

如果不想暴露数据库端口到局域网，编辑 `docker-compose.nas-local.yml`，注释掉 MySQL 和 MongoDB 的 `ports`：

```yaml
mysql:
  # ports:
  #   - "3306:3306"

mongo:
  # ports:
  #   - "27017:27017"
```

这样数据库只能从容器内部访问，更加安全。

---

## 常用命令

```bash
# 查看服务状态
docker-compose -f deploy/docker-compose.nas-local.yml ps

# 查看日志
docker-compose -f deploy/docker-compose.nas-local.yml logs -f backend
docker-compose -f deploy/docker-compose.nas-local.yml logs -f web

# 停止服务
docker-compose -f deploy/docker-compose.nas-local.yml down

# 重启服务
docker-compose -f deploy/docker-compose.nas-local.yml restart

# 进入容器调试
docker-compose -f deploy/docker-compose.nas-local.yml exec backend bash

# 手动备份
docker-compose -f deploy/docker-compose.nas-local.yml exec backup /backup.sh

# 查看备份列表
docker-compose -f deploy/docker-compose.nas-local.yml exec backup ls -lh /backups
```

---

## 访问地址

| 服务 | 地址 | 说明 |
|------|------|------|
| Web 界面 | http://<NAS_IP> | 默认 80 端口 |
| API 接口 | http://<NAS_IP>:8000 | 后端服务 |
| MySQL | <NAS_IP>:3306 | 如需外部连接 |
| MongoDB | <NAS_IP>:27017 | 如需外部连接 |

**注意：** 生产环境建议不要暴露数据库端口，仅在需要时临时开启。

---

## 备份策略

### 自动备份

Backup 容器默认每日自动备份：
- MySQL 全量备份
- MongoDB 全量备份
- 保留最近 30 份
- 备份存储在 `./backups` 目录

### 手动备份

```bash
# 进入 backup 容器执行备份
docker-compose -f deploy/docker-compose.nas-local.yml exec backup /backup.sh
```

### 备份文件位置

```
/volume1/docker/rental-lcm/backups/
├── backup_20261212_030000.sql.gz
├── backup_20261212_030000.mongo.gz
└── ...
```

---

## 故障排查

### 服务无法启动

```bash
# 查看详细日志
docker-compose -f deploy/docker-compose.nas-local.yml logs

# 检查端口占用
docker-compose -f deploy/docker-compose.nas-local.yml ps

# 检查磁盘空间
df -h /volume1/docker/rental-lcm
```

### 数据库连接失败

```bash
# 检查 MySQL 状态
docker-compose -f deploy/docker-compose.nas-local.yml exec mysql mysqladmin ping -h127.0.0.1 -pCHANGE_ME_ROOT_PASS

# 检查 MongoDB 状态
docker-compose -f deploy/docker-compose.nas-local.yml exec mongo mongosh --eval "db.adminCommand('ping')"
```

### 前端无法访问

```bash
# 检查 Web 容器日志
docker-compose -f deploy/docker-compose.nas-local.yml logs web

# 检查端口占用
netstat -tulpn | grep :80
```

---

## 安全建议

1. **修改默认密码**：首次登录后立即修改管理员密码
2. **限制数据库端口**：生产环境注释掉 MySQL/MongoDB 的 ports 映射
3. **定期备份**：确认 backup 容器正常运行，定期检查备份文件
4. **更新镜像**：定期更新 Docker 镜像以获取安全补丁
5. **防火墙**：在 NAS 防火墙中限制只允许可信 IP 访问

---

## 升级指南

```bash
# 1. 拉取最新代码（如果使用 git）
cd /volume1/docker/rental-lcm
git pull

# 2. 重新构建镜像
cd deploy
docker-compose -f docker-compose.nas-local.yml build --no-cache

# 3. 执行数据库迁移
docker-compose -f docker-compose.nas-local.yml exec backend python manage.py migrate --noinput

# 4. 重启服务
docker-compose -f docker-compose.nas-local.yml up -d --force-recreate
```

---

## 下一步：生产环境

当需要对外提供服务时，建议：

1. 准备一个域名并接入 Cloudflare
2. 创建 Cloudflare Tunnel
3. 使用 `docker-compose.prod.yml` 替代 `docker-compose.nas-local.yml`
4. 参考 `docs/production-deployment.md` 完成生产环境配置
