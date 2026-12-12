# NAS 手动部署指南（无脚本版）

## 第一步：准备目录

```bash
ssh admin@192.168.50.10
cd /volume1/docker
mkdir -p rental-lcm/{data/mysql,data/mongo,backups}
cd rental-lcm
```

## 第二步：创建 docker-compose.yml

```bash
cat > docker-compose.yml << 'EOF'
version: "3.8"

services:
  mysql:
    image: mysql:8.4
    restart: unless-stopped
    command: ["--character-set-server=utf8mb4", "--collation-server=utf8mb4_0900_ai_ci"]
    environment:
      MYSQL_DATABASE: rental_lcm
      MYSQL_USER: rental
      MYSQL_PASSWORD: CHANGE_ME_MYSQL_PASS
      MYSQL_ROOT_PASSWORD: CHANGE_ME_ROOT_PASS
    volumes:
      - ./data/mysql:/var/lib/mysql
    networks: [app]

  mongo:
    image: mongo:7
    restart: unless-stopped
    command: ["--auth"]
    environment:
      MONGO_INITDB_ROOT_USERNAME: rental
      MONGO_INITDB_ROOT_PASSWORD: CHANGE_ME_MYSQL_PASS
    volumes:
      - ./data/mongo:/data/db
    networks: [app]

  backend:
    build:
      context: ../code/backend
      args: {REQS: prod}
    restart: unless-stopped
    environment:
      DJANGO_SETTINGS_MODULE: config.settings.prod
      DJANGO_SECRET_KEY: nas-local-secret-key-123456789
      DJANGO_ALLOWED_HOSTS: '*'
      MYSQL_HOST: mysql
      MYSQL_DB: rental_lcm
      MYSQL_USER: rental
      MYSQL_PASSWORD: CHANGE_ME_MYSQL_PASS
      MONGO_URL: mongodb://rental:CHANGE_ME_MYSQL_PASS@mongo:27017/?authSource=admin
      SESSION_TTL_HOURS: "12"
    ports:
      - "8000:8000"
    depends_on:
      - mysql
      - mongo
    networks: [app]

  web:
    build:
      context: ../code/frontend
    restart: unless-stopped
    ports:
      - "80:80"
    depends_on:
      - backend
    networks: [app]

networks:
  app:
EOF
```

## 第三步：上传代码到 NAS

在 Mac 上执行：

```bash
cd /Users/chiyuanwu/Downloads/rental-lcm-main

# 确保 backend 和 frontend 目录存在
ls backend/Dockerfile
ls frontend/Dockerfile

# 打包代码
tar -czf code.tar.gz backend frontend

# 上传到 NAS（如果 SSH 能连）
scp code.tar.gz admin@192.168.50.10:/volume1/docker/rental-lcm/

# 在 NAS 上解压
cd /volume1/docker/rental-lcm
tar -xzf code.tar.gz
mv backend frontend code/
```

如果 SSH 不能传文件，用 File Station 上传：
1. 把 `backend` 和 `frontend` 文件夹上传到 `/volume1/docker/rental-lcm/code/`

## 第四步：启动服务

```bash
cd /volume1/docker/rental-lcm
sudo docker-compose up -d
```

## 第五步：等待并检查

```bash
# 查看容器状态
sudo docker-compose ps

# 查看日志
sudo docker-compose logs -f

# 等待 1 分钟，让数据库启动
sleep 60
```

## 第六步：执行数据库迁移

```bash
sudo docker-compose exec backend python manage.py migrate --noinput
```

## 第七步：创建管理员

```bash
sudo docker-compose exec backend python manage.py shell << 'PYTHON'
from django.contrib.auth.hashers import make_password
from apps.accounts.models import User, Role

role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(name='系统管理员', is_system=True, description='系统内置管理员')

u = User.objects.filter(username='admin').first()
if not u:
    u = User(username='admin', name='管理员', status='启用', main_role=role)

u.password = make_password('CHANGE_ME_ADMIN_PASS', hasher='pbkdf2_sha256')
u.status = '启用'
u.must_change_password = False
u.save()
print('管理员已创建: admin')
PYTHON
```

## 第八步：访问系统

```
http://192.168.50.10
```

**账号：admin / CHANGE_ME_ADMIN_PASS**

---

## 常用命令

```bash
# 停止服务
sudo docker-compose down

# 重启服务
sudo docker-compose restart

# 查看日志
sudo docker-compose logs -f backend
sudo docker-compose logs -f web

# 进入容器
sudo docker-compose exec backend bash
sudo docker-compose exec mysql mysql -u root -p

# 重新构建
sudo docker-compose build --no-cache
```
