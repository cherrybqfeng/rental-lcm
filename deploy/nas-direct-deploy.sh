#!/bin/bash
# 群晖 NAS 直接部署脚本（无需 Docker 镜像构建）
# 用法：ssh admin@<NAS_IP> 'bash -s' < nas-direct-deploy.sh

set -e

echo "=== Rental LCM NAS 直接部署 ==="
echo ""

# 配置
DEPLOY_DIR="/volume1/docker/rental-lcm"

echo "部署目录: $DEPLOY_DIR"
echo ""

# 1. 创建目录
echo "[1/8] 创建目录..."
mkdir -p $DEPLOY_DIR/{code,logs,backups}

# 2. 上传代码（需要用户手动上传或使用 scp）
echo ""
echo "[2/8] 代码上传"
echo "请将代码上传到: $DEPLOY_DIR/code"
echo "可以执行："
echo "  scp -r /Users/chiyuanwu/Downloads/rental-lcm-main/* admin@<NAS_IP>:$DEPLOY_DIR/code/"
echo ""
read -p "代码已上传？(y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "请先上传代码后再运行此脚本"
    exit 1
fi

# 3. 安装 Python 3.12
echo ""
echo "[3/8] 安装 Python 3.12..."
if ! command -v python3.12 &> /dev/null; then
    echo "通过 Synology Package Center 安装 Python 3.12"
    echo "或执行: sudo synopkg install Python3"
    read -p "Python 3.12 已安装？(y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "请先安装 Python 3.12"
        exit 1
    fi
fi

# 4. 安装 Node.js
echo ""
echo "[4/8] 安装 Node.js 22..."
if ! command -v node &> /dev/null; then
    echo "请从 https://nodejs.org/ 下载 Node.js 22 并安装"
    read -p "Node.js 已安装？(y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "请先安装 Node.js 22"
        exit 1
    fi
fi

# 5. 安装 MySQL
echo ""
echo "[5/8] 安装 MySQL..."
if ! command -v mysql &> /dev/null; then
    echo "通过 Synology Package Center 安装 MySQL 8.4"
    read -p "MySQL 已安装？(y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "请先安装 MySQL"
        exit 1
    fi
fi

# 6. 安装 MongoDB
echo ""
echo "[6/8] 安装 MongoDB..."
if ! command -v mongosh &> /dev/null; then
    echo "请安装 MongoDB Community Edition"
    echo "下载地址: https://www.mongodb.com/try/download/community"
    read -p "MongoDB 已安装？(y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "请先安装 MongoDB"
        exit 1
    fi
fi

# 7. 配置数据库
echo ""
echo "[7/8] 配置数据库..."
echo "请确保 MySQL 和 MongoDB 已启动"
echo "MySQL 默认用户: root, 密码: 你的root密码"
echo ""

read -p "MySQL root 密码: " -s MYSQL_ROOT_PASS
echo ""

# 创建数据库
mysql -u root -p$MYSQL_ROOT_PASS -e "CREATE DATABASE IF NOT EXISTS rental_lcm CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;" 2>/dev/null || {
    echo "MySQL 连接失败，请检查密码"
    exit 1
}

mysql -u root -p$MYSQL_ROOT_PASS -e "CREATE USER IF NOT EXISTS 'rental'@'%' IDENTIFIED BY 'CHANGE_ME_MYSQL_PASS';" 2>/dev/null || true
mysql -u root -p$MYSQL_ROOT_PASS -e "GRANT ALL PRIVILEGES ON rental_lcm.* TO 'rental'@'%';" 2>/dev/null || true
mysql -u root -p$MYSQL_ROOT_PASS -e "FLUSH PRIVILEGES;" 2>/dev/null || true

echo "数据库创建完成"

# 8. 安装后端依赖
echo ""
echo "[8/8] 安装依赖并启动服务..."
cd $DEPLOY_DIR/code/backend

# 创建虚拟环境
python3.12 -m venv venv
source venv/bin/activate

# 安装依赖
pip install --upgrade pip
pip install -r requirements/prod.txt

# 执行迁移
python manage.py migrate --noinput
python manage.py seed_rbac

# 创建管理员
python manage.py shell -c "
from apps.accounts.models import User, Role
role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(name='系统管理员', is_system=True)
u = User.objects.filter(username='admin').first()
if not u:
    u = User.objects.create_user(username='admin', password='CHANGE_ME_ADMIN_PASS', name='管理员', main_role=role)
    u.status = '启用'
    u.save()
    print('Created: admin / CHANGE_ME_ADMIN_PASS')
else:
    u.set_password('CHANGE_ME_ADMIN_PASS')
    u.save()
    print('Password reset: admin / CHANGE_ME_ADMIN_PASS')
"

# 启动后端（后台）
nohup python manage.py runserver 0.0.0.0:8000 > $DEPLOY_DIR/logs/backend.log 2>&1 &
echo $! > $DEPLOY_DIR/backend.pid

echo ""
echo "后端已启动，PID: $(cat $DEPLOY_DIR/backend.pid)"

# 启动前端
cd $DEPLOY_DIR/code/frontend
npm ci
nohup npm run dev -- --host 0.0.0.0 --port 80 > $DEPLOY_DIR/logs/frontend.log 2>&1 &
echo $! > $DEPLOY_DIR/web.pid

echo ""
echo "前端已启动，PID: $(cat $DEPLOY_DIR/web.pid)"

echo ""
echo "=== 部署完成 ==="
echo ""
echo "访问地址:"
echo "  前端: http://$(hostname -I | awk '{print $1}')/"
echo "  后端: http://$(hostname -I | awk '{print $1}'):8000"
echo ""
echo "查看日志:"
echo "  后端: tail -f $DEPLOY_DIR/logs/backend.log"
echo "  前端: tail -f $DEPLOY_DIR/logs/frontend.log"
echo ""
echo "停止服务:"
echo "  kill \$(cat $DEPLOY_DIR/backend.pid)"
echo "  kill \$(cat $DEPLOY_DIR/web.pid)"
