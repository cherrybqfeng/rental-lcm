# 群晖 NAS 局域网 Docker 部署指南

## 概述
- **部署方式**: 纯局域网，无公网访问
- **访问地址**: `http://<NAS_IP>` (前端) + `http://<NAS_IP>:8000` (后端 API)
- **数据存储**: `/volume1/docker/rental-lcm/`
- **更新方式**: 手动构建 + 导出镜像 + NAS 加载

---

## 第一步：Mac 上准备代码和镜像

### 1.1 确保代码已保存
```bash
cd /Users/chiyuanwu/Downloads/rental-lcm-main
git status  # 确认无未保存修改
```

### 1.2 构建 Docker 镜像（需 Docker Desktop）
```bash
# 1. 后端镜像
docker build -t rental-lcm-backend:local ./backend

# 2. 前端镜像
docker build -t rental-lcm-web:local ./frontend

# 3. 查看镜像
docker images | grep rental-lcm
```

### 1.3 导出镜像
```bash
mkdir -p ~/Desktop/rental-lcm-deploy

# 导出镜像
docker save -o ~/Desktop/rental-lcm-deploy/backend-local.tar rental-lcm-backend:local
docker save -o ~/Desktop/rental-lcm-deploy/web-local.tar rental-lcm-web:local

# 可选：导出基础镜像（如果 NAS 无法访问 Docker Hub）
docker pull mysql:8.4
docker pull mongo:7
docker save -o ~/Desktop/rental-lcm-deploy/mysql-8.4.tar mysql:8.4
docker save -o ~/Desktop/rental-lcm-deploy/mongo-7.tar mongo:7

# 打包代码
tar czf ~/Desktop/rental-lcm-deploy/code.tar.gz \
  backend frontend deploy docs README.md .gitignore
```

---

## 第二步：上传到群晖 NAS

### 方式 A：通过 SCP（推荐）
```bash
# Mac 终端执行
scp -r ~/Desktop/rental-lcm-deploy admin@<NAS_IP>:/volume1/docker/

# 登录 NAS 解压
ssh admin@<NAS_IP>
cd /volume1/docker/rental-lcm-deploy
tar xzf code.tar.gz -C ../rental-lcm-code/
```

### 方式 B：通过 File Station
1. 打开群晖 DSM → File Station
2. 进入 `/volume1/docker/`
3. 新建文件夹 `rental-lcm`
4. 上传 `~/Desktop/rental-lcm-deploy` 中的所有文件

---

## 第三步：NAS 上初始化部署

### 3.1 SSH 登录 NAS
```bash
ssh admin@<NAS_IP>
cd /volume1/docker/rental-lcm-deploy
```

### 3.2 解压代码
```bash
mkdir -p /volume1/docker/rental-lcm
tar xzf code.tar.gz -C /volume1/docker/rental-lcm/
cd /volume1/docker/rental-lcm/deploy
```

### 3.3 加载镜像
```bash
# 加载基础镜像
docker load -i ../rental-lcm-deploy/mysql-8.4.tar
docker load -i ../rental-lcm-deploy/mongo-7.tar

# 加载业务镜像
docker load -i ../rental-lcm-deploy/backend-local.tar
docker load -i ../rental-lcm-deploy/web-local.tar

# 标记镜像为本地使用
docker tag rental-lcm-backend:local rental-lcm-backend:latest
docker tag rental-lcm-web:local rental-lcm-web:latest
```

### 3.4 创建数据目录
```bash
mkdir -p /volume1/docker/rental-lcm/{mysql,mongo,backups}
```

---

## 第四步：启动服务

### 4.1 使用本地部署配置启动
```bash
cd /volume1/docker/rental-lcm/deploy

# 首次启动（自动创建数据库）
docker compose -f docker-compose.local.yml up -d

# 等待数据库就绪（约 30 秒）
sleep 30
```

### 4.2 执行数据库迁移
```bash
docker compose -f docker-compose.local.yml exec backend \
  python manage.py migrate --noinput
```

### 4.3 初始化角色权限
```bash
docker compose -f docker-compose.local.yml exec backend \
  python manage.py seed_rbac
```

### 4.4 创建管理员账号
```bash
docker compose -f docker-compose.local.yml exec backend python manage.py shell -c "
from apps.accounts.models import User, Role
role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(name='系统管理员', is_system=True, description='系统管理员')
u = User.objects.filter(username='admin').first()
if not u:
    u = User.objects.create_user(username='admin', password='CHANGE_ME_ADMIN_PASS', name='管理员', main_role=role)
    u.status = '启用'
    u.save()
    print('创建成功: admin / CHANGE_ME_ADMIN_PASS')
else:
    u.set_password('CHANGE_ME_ADMIN_PASS')
    u.save()
    print('密码已重置: admin / CHANGE_ME_ADMIN_PASS')
"
```

---

## 第五步：验证访问

### 5.1 检查服务状态
```bash
docker compose -f docker-compose.local.yml ps
```

### 5.2 查看日志
```bash
docker compose -f docker-compose.local.yml logs -f
```

### 5.3 浏览器访问
```
http://<NAS_IP>/          # 前端
http://<NAS_IP>:8000/     # 后端 API
http://<NAS_IP>:8000/api/v1/healthz  # 健康检查
```

### 5.4 登录
- 用户名：`admin`
- 密码：`CHANGE_ME_ADMIN_PASS`

---

## 第六步：后续更新（手动版本）

当代码有更新时，重复以下流程：

### 6.1 Mac 上重新构建
```bash
cd /Users/chiyuanwu/Downloads/rental-lcm-main

# 构建新镜像
docker build -t rental-lcm-backend:v1.1 ./backend
docker build -t rental-lcm-web:v1.1 ./frontend

# 导出
docker save -o ~/Desktop/rental-lcm-deploy/backend-v1.1.tar rental-lcm-backend:v1.1
docker save -o ~/Desktop/rental-lcm-deploy/web-v1.1.tar rental-lcm-web:v1.1
```

### 6.2 上传到 NAS
```bash
scp ~/Desktop/rental-lcm-deploy/backend-v1.1.tar admin@<NAS_IP>:/volume1/docker/rental-lcm/
scp ~/Desktop/rental-lcm-deploy/web-v1.1.tar admin@<NAS_IP>:/volume1/docker/rental-lcm/
```

### 6.3 NAS 上更新
```bash
ssh admin@<NAS_IP>
cd /volume1/docker/rental-lcm/deploy

# 备份数据
cp -r ../mysql ../backups/mysql-$(date +%Y%m%d_%H%M%S)
cp -r ../mongo ../backups/mongo-$(date +%Y%m%d_%H%M%S)

# 停止服务
docker compose -f docker-compose.local.yml down

# 加载新镜像
docker load -i ../backend-v1.1.tar
docker load -i ../web-v1.1.tar

# 更新 docker-compose 使用新标签
sed -i 's/:local/:v1.1/g' docker-compose.local.yml

# 启动
docker compose -f docker-compose.local.yml up -d

# 执行迁移
docker compose -f docker-compose.local.yml exec backend python manage.py migrate
```

---

## 第七步：常用命令速查

```bash
# 查看容器状态
docker compose -f docker-compose.local.yml ps

# 查看日志
docker compose -f docker-compose.local.yml logs -f backend
docker compose -f docker-compose.local.yml logs -f web

# 重启服务
docker compose -f docker-compose.local.yml restart

# 停止服务
docker compose -f docker-compose.local.yml down

# 进入容器调试
docker compose -f docker-compose.local.yml exec backend bash
docker compose -f docker-compose.local.yml exec mysql mysql -u rental -p

# 查看数据库
docker compose -f docker-compose.local.yml exec mysql mysql -u root -p -e "SHOW DATABASES;"

# 备份数据
cp -r /volume1/docker/rental-lcm/mysql /volume1/docker/rental-lcm/backups/mysql-$(date +%Y%m%d)
cp -r /volume1/docker/rental-lcm/mongo /volume1/docker/rental-lcm/backups/mongo-$(date +%Y%m%d)
```

---

## 文件说明

| 文件 | 说明 |
|------|------|
| `docker-compose.local.yml` | 局域网部署配置 |
| `scripts/update-local.sh` | 一键更新脚本 |
| `mysql/` | MySQL 数据目录 |
| `mongo/` | MongoDB 数据目录 |
| `backups/` | 备份目录 |

---

## 注意事项

1. **首次登录必须改密**：系统会自动提示修改密码
2. **定期备份**：建议设置定时任务备份 `mysql/` 和 `mongo/` 目录
3. **版本管理**：每次更新保留镜像 tar 文件，便于回滚
4. **日志清理**：定期清理旧日志释放空间
