#!/bin/bash
# NAS 本地部署脚本 - 局域网访问

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=== rental-lcm NAS 本地部署 ==="
echo ""

# 检查 Docker
echo "[1/8] 检查 Docker..."
if ! command -v docker &> /dev/null; then
    echo "错误: Docker 未安装"
    exit 1
fi
if ! command -v docker-compose &> /dev/null; then
    echo "错误: Docker Compose 未安装"
    exit 1
fi
echo "✓ Docker 已安装"

# 创建数据目录
echo ""
echo "[2/8] 创建数据目录..."
cd "$PROJECT_DIR"
mkdir -p data/mysql data/mongo backups logs
echo "✓ 目录创建完成"

# 生成密钥
echo ""
echo "[3/8] 生成 Django 密钥..."
SECRET_KEY=$(openssl rand -base64 48 2>/dev/null || head -c 48 /dev/urandom | base64)
echo "DJANGO_SECRET_KEY=$SECRET_KEY" > deploy/.env.local
echo "✓ 密钥已生成"

# 构建镜像
echo ""
echo "[4/8] 构建 Docker 镜像..."
cd "$PROJECT_DIR/deploy"
export COMPOSE_HTTP_TIMEOUT=300
docker-compose -f docker-compose.nas-local.yml build --no-cache
echo "✓ 镜像构建完成"

# 启动服务
echo ""
echo "[5/8] 启动服务..."
docker-compose -f docker-compose.nas-local.yml up -d
echo "✓ 服务已启动"

# 等待数据库就绪
echo ""
echo "[6/8] 等待数据库就绪..."
sleep 10
MAX_RETRY=30
RETRY=0
while ! docker-compose -f docker-compose.nas-local.yml exec -T mysql mysqladmin ping -h127.0.0.1 -pCHANGE_ME_ROOT_PASS &>/dev/null; do
    RETRY=$((RETRY + 1))
    if [ $RETRY -ge $MAX_RETRY ]; then
        echo "错误: 数据库启动超时"
        exit 1
    fi
    echo "  等待数据库... ($RETRY/$MAX_RETRY)"
    sleep 2
done
echo "✓ 数据库已就绪"

# 执行迁移
echo ""
echo "[7/8] 执行数据库迁移..."
docker-compose -f docker-compose.nas-local.yml exec -T backend python manage.py migrate --noinput
echo "✓ 迁移完成"

# 创建管理员
echo ""
echo "[8/8] 创建管理员账号..."
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
ADMIN_PASSWORD="${ADMIN_INITIAL_PASSWORD:-CHANGE_ME_ADMIN_PASS}"
docker-compose -f docker-compose.nas-local.yml exec -T backend bash -c "
export ADMIN_USERNAME='\$ADMIN_USERNAME'
export ADMIN_INITIAL_PASSWORD='\$ADMIN_PASSWORD'
python manage.py shell << 'PYTHON'
import os
from django.contrib.auth.hashers import make_password
from apps.accounts.models import User, Role

role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(name='系统管理员', is_system=True, description='系统内置管理员')

u = User.objects.filter(username='\$ADMIN_USERNAME').first()
if not u:
    u = User(username='\$ADMIN_USERNAME', name='管理员', status='启用', main_role=role)

u.password = make_password('\$ADMIN_PASSWORD', hasher='pbkdf2_sha256')
u.status = '启用'
u.must_change_password = False
u.save()
print(f'管理员已创建/更新: \$ADMIN_USERNAME')
PYTHON
"
echo "✓ 管理员创建完成"

# 显示访问信息
echo ""
echo "========================================"
echo "🎉 部署成功！"
echo "========================================"
echo ""
echo "访问地址:"
echo "  - Web 界面: http://<NAS_IP>:80"
echo "  - API 接口: http://<NAS_IP>:8000"
echo ""
echo "管理员账号:"
echo "  - 用户名: \$ADMIN_USERNAME"
echo "  - 密码: \$ADMIN_PASSWORD"
echo ""
echo "========================================"
