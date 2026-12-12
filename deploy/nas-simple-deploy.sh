#!/bin/bash
# 群晖 NAS 简单部署脚本（使用本地源码运行，无需构建 Docker 镜像）
# 用法：ssh admin@<NAS_IP> 'bash -s' < nas-simple-deploy.sh

set -e

echo "=== Rental LCM NAS 简单部署 ==="
echo ""

# 配置
NAS_IP="${1:-192.168.1.100}"  # 默认 NAS IP，可修改
DEPLOY_DIR="/volume1/docker/rental-lcm"

echo "NAS IP: $NAS_IP"
echo "部署目录: $DEPLOY_DIR"
echo ""

# 1. 在 NAS 上创建目录
echo "[1/6] 在 NAS 上创建目录..."
ssh admin@$NAS_IP "mkdir -p $DEPLOY_DIR/{code,mysql,mongo,backups}"

# 2. 打包并上传代码
echo ""
echo "[2/6] 打包代码..."
cd /Users/chiyuanwu/Downloads/rental-lcm-main

# 创建临时部署包
TEMP_DIR=$(mktemp -d)
mkdir -p $TEMP_DIR/rental-lcm/{backend,frontend,deploy}

# 复制必要文件
cp -r backend/* $TEMP_DIR/rental-lcm/backend/
cp -r frontend/* $TEMP_DIR/rental-lcm/frontend/
cp -r deploy/* $TEMP_DIR/rental-lcm/deploy/
cp README.md $TEMP_DIR/rental-lcm/ 2>/dev/null || true

# 打包
cd $TEMP_DIR
tar czf rental-lcm-code.tar.gz rental-lcm/
echo "代码包大小: $(du -h rental-lcm-code.tar.gz | cut -f1)"

echo ""
echo "[3/6] 上传到 NAS..."
scp rental-lcm-code.tar.gz admin@$NAS_IP:$DEPLOY_DIR/

# 4. 在 NAS 上解压
echo ""
echo "[4/6] 在 NAS 上解压代码..."
ssh admin@$NAS_IP "cd $DEPLOY_DIR && tar xzf rental-lcm-code.tar.gz && mv rental-lcm code"

# 5. 创建 Docker Compose 配置
echo ""
echo "[5/6] 创建 Docker Compose 配置..."
ssh admin@$NAS_IP "cat > $DEPLOY_DIR/docker-compose.yml << 'EOF'
name: rental-lcm

services:
  mysql:
    image: mysql:8.4
    command: [\"--character-set-server=utf8mb4\", \"--collation-server=utf8mb4_0900_ai_ci\"]
    environment:
      MYSQL_DATABASE: rental_lcm
      MYSQL_USER: rental
      MYSQL_PASSWORD: CHANGE_ME_MYSQL_PASS
      MYSQL_ROOT_PASSWORD: CHANGE_ME_ROOT_PASS
    ports:
      - \"3306:3306\"
    volumes:
      - $DEPLOY_DIR/mysql:/var/lib/mysql
    healthcheck:
      test: [\"CMD\", \"mysqladmin\", \"ping\", \"-h\", \"127.0.0.1\", \"-pCHANGE_ME_ROOT_PASS\"]
      interval: 10s
      retries: 10

  mongo:
    image: mongo:7
    ports:
      - \"27017:27017\"
    volumes:
      - $DEPLOY_DIR/mongo:/data/db

  backend:
    image: python:3.12-slim
    working_dir: /app
    command: >
      sh -c \"apt-get update &&
      apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev curl &&
      rm -rf /var/lib/apt/lists/* &&
      pip install -r requirements/prod.txt &&
      python manage.py migrate --noinput &&
      python manage.py seed_rbac &&
      python manage.py runserver 0.0.0.0:8000\"
    environment:
      DJANGO_SETTINGS_MODULE: config.settings.local
      MYSQL_HOST: mysql
      MYSQL_DB: rental_lcm
      MYSQL_USER: rental
      MYSQL_PASSWORD: CHANGE_ME_MYSQL_PASS
      MYSQL_ROOT_PASSWORD: CHANGE_ME_ROOT_PASS
      MONGO_URL: mongodb://mongo:27017
      SESSION_TTL_HOURS: \"12\"
      LOGIN_MAX_FAILS: \"5\"
      LOGIN_LOCK_MINUTES: \"15\"
    volumes:
      - $DEPLOY_DIR/code/backend:/app
    ports:
      - \"8000:8000\"
    depends_on:
      mysql: {condition: service_healthy}
      mongo: {condition: service_started}

  web:
    image: node:22-alpine
    working_dir: /app
    command: >
      sh -c \"npm ci && npm run dev -- --host 0.0.0.0 --port 80\"
    environment:
      VITE_API_PROXY: http://backend:8000
    volumes:
      - $DEPLOY_DIR/code/frontend:/app
    ports:
      - \"80:80\"
    depends_on:
      - backend
EOF"

# 6. 启动服务
echo ""
echo "[6/6] 启动服务..."
echo "这会在 NAS 上启动 MySQL + MongoDB + 后端 + 前端"
echo "首次启动需要 2-3 分钟安装依赖..."
echo ""
ssh admin@$NAS_IP "cd $DEPLOY_DIR && docker compose up -d"

# 清理
cd /
rm -rf $TEMP_DIR

echo ""
echo "=== 部署完成 ==="
echo ""
echo "访问地址:"
echo "  前端: http://$NAS_IP/"
echo "  后端: http://$NAS_IP:8000"
echo ""
echo "查看状态:"
echo "  ssh admin@$NAS_IP 'docker compose -f $DEPLOY_DIR/docker-compose.yml ps'"
echo ""
echo "创建管理员账号（首次）:"
echo "  ssh admin@$NAS_IP"
echo "  cd $DEPLOY_DIR"
echo "  docker compose exec backend python manage.py shell -c \""
echo "  from apps.accounts.models import User, Role"
echo "  role = Role.objects.filter(name='系统管理员').first() or Role.objects.create(name='系统管理员', is_system=True)"
echo "  u = User.objects.filter(username='admin').first()"
echo "  if not u:"
echo "      u = User.objects.create_user(username='admin', password='CHANGE_ME_ADMIN_PASS', name='管理员', main_role=role)"
echo "      u.status = '启用'"
echo "      u.save()"
echo "      print('Created: admin / CHANGE_ME_ADMIN_PASS')"
echo "  else:"
echo "      u.set_password('CHANGE_ME_ADMIN_PASS')"
echo "      u.save()"
echo "      print('Password reset: admin / CHANGE_ME_ADMIN_PASS')"
echo "  \""
echo ""
echo "查看日志:"
echo "  ssh admin@$NAS_IP 'docker compose -f $DEPLOY_DIR/docker-compose.yml logs -f'"
