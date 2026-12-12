#!/bin/bash
# 群晖 NAS 快速部署脚本（一键运行）
# 用法: ssh admin@<NAS_IP> 'bash -s' < nas-quick-deploy.sh

set -e

echo "=========================================="
echo "  Rental LCM NAS 快速部署"
echo "=========================================="
echo ""

# 配置
NAS_CODE_DIR="/volume1/docker/rental-lcm"
NAS_IP=$(hostname -I | awk '{print $1}')

echo "NAS IP: $NAS_IP"
echo "部署目录: $NAS_CODE_DIR"
echo ""

# 步骤1: 创建目录
echo "[1/6] 创建部署目录..."
mkdir -p $NAS_CODE_DIR/{code,logs,backups,mysql_data,mongo_data}
echo "✓ 目录已创建"

# 步骤2: 检查代码是否存在
echo ""
echo "[2/6] 检查代码..."
if [ ! -d "$NAS_CODE_DIR/code/backend" ] || [ ! -d "$NAS_CODE_DIR/code/frontend" ]; then
    echo "✗ 代码不存在！"
    echo ""
    echo "请先将代码上传到: $NAS_CODE_DIR/code/"
    echo "执行命令（在 Mac 上）:"
    echo "  cd /Users/chiyuanwu/Downloads/rental-lcm-main"
    echo "  tar czf code.tar.gz backend frontend deploy docs README.md .gitignore"
    echo "  scp code.tar.gz admin@$NAS_IP:$NAS_CODE_DIR/"
    echo ""
    echo "然后在 NAS 上执行:"
    echo "  cd $NAS_CODE_DIR && tar xzf code.tar.gz"
    exit 1
fi
echo "✓ 代码已存在"

# 步骤3: 启动 MySQL (Docker)
echo ""
echo "[3/6] 启动 MySQL..."
if ! docker ps | grep -q rental-mysql; then
    docker run -d \
        --name rental-mysql \
        --restart unless-stopped \
        -p 3306:3306 \
        -e MYSQL_ROOT_PASSWORD=CHANGE_ME_ROOT_PASS \
        -e MYSQL_DATABASE=rental_lcm \
        -e MYSQL_USER=rental \
        -e MYSQL_PASSWORD=CHANGE_ME_MYSQL_PASS \
        -v $NAS_CODE_DIR/mysql_data:/var/lib/mysql \
        mysql:8.4 \
        --character-set-server=utf8mb4 \
        --collation-server=utf8mb4_0900_ai_ci \
        2>/dev/null || {
        echo "✗ MySQL 启动失败，请检查 Docker 是否安装"
        exit 1
    }
    echo "✓ MySQL 已启动 (Docker)"
    echo "  等待数据库就绪..."
    sleep 15
else
    echo "✓ MySQL 已在运行"
fi

# 步骤4: 启动 MongoDB (Docker)
echo ""
echo "[4/6] 启动 MongoDB..."
if ! docker ps | grep -q rental-mongo; then
    docker run -d \
        --name rental-mongo \
        --restart unless-stopped \
        -p 27017:27017 \
        -v $NAS_CODE_DIR/mongo_data:/data/db \
        mongo:7 \
        2>/dev/null || {
        echo "✗ MongoDB 启动失败"
        exit 1
    }
    echo "✓ MongoDB 已启动 (Docker)"
    sleep 5
else
    echo "✓ MongoDB 已在运行"
fi

# 步骤5: 启动后端
echo ""
echo "[5/6] 配置并启动后端..."
cd $NAS_CODE_DIR/code/backend

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "  创建 Python 虚拟环境..."
    python3 -m venv venv
fi

# 激活环境
source venv/bin/activate

# 安装依赖
if [ ! -f "venv/.deps-installed" ]; then
    echo "  安装 Python 依赖..."
    pip install --upgrade pip -q
    pip install -r requirements/prod.txt -q
    touch venv/.deps-installed
fi

# 设置环境变量
export DJANGO_SETTINGS_MODULE=config.settings.local
export MYSQL_HOST=127.0.0.1
export MYSQL_PORT=3306

# 执行迁移
echo "  执行数据库迁移..."
python manage.py migrate --noinput 2>/dev/null || true

# 初始化角色权限
echo "  初始化角色权限..."
python manage.py seed_rbac 2>/dev/null || true

# 创建管理员
echo "  创建管理员账号..."
python manage.py shell -c "
from apps.accounts.models import User, Role
try:
    role = Role.objects.filter(name='系统管理员').first()
    if not role:
        role = Role.objects.create(name='系统管理员', is_system=True)
    u = User.objects.filter(username='admin').first()
    if not u:
        u = User.objects.create_user(username='admin', password='CHANGE_ME_ADMIN_PASS', name='管理员', main_role=role)
        u.status = '启用'
        u.save()
        print('✓ 创建管理员: admin / CHANGE_ME_ADMIN_PASS')
    else:
        u.set_password('CHANGE_ME_ADMIN_PASS')
        u.save()
        print('✓ 重置密码: admin / CHANGE_ME_ADMIN_PASS')
except Exception as e:
    print('注意:', e)
" 2>/dev/null || true

# 启动后端服务
if [ -f "$NAS_CODE_DIR/backend.pid" ]; then
    kill $(cat $NAS_CODE_DIR/backend.pid) 2>/dev/null || true
fi

nohup python manage.py runserver 0.0.0.0:8000 > $NAS_CODE_DIR/logs/backend.log 2>&1 &
echo $! > $NAS_CODE_DIR/backend.pid
echo "✓ 后端已启动 (PID: $(cat $NAS_CODE_DIR/backend.pid))"

# 步骤6: 启动前端
echo ""
echo "[6/6] 配置并启动前端..."
cd $NAS_CODE_DIR/code/frontend

# 安装依赖
if [ ! -d "node_modules" ]; then
    echo "  安装 Node 依赖..."
    npm ci --silent 2>/dev/null || npm install
fi

# 启动前端
if [ -f "$NAS_CODE_DIR/web.pid" ]; then
    kill $(cat $NAS_CODE_DIR/web.pid) 2>/dev/null || true
fi

nohup npm run dev -- --host 0.0.0.0 --port 80 > $NAS_CODE_DIR/logs/frontend.log 2>&1 &
echo $! > $NAS_CODE_DIR/web.pid
echo "✓ 前端已启动 (PID: $(cat $NAS_CODE_DIR/web.pid))"

# 完成
echo ""
echo "=========================================="
echo "  部署完成！"
echo "=========================================="
echo ""
echo "访问地址:"
echo "  前端界面: http://$NAS_IP/"
echo "  后端 API: http://$NAS_IP:8000/"
echo "  健康检查: http://$NAS_IP:8000/api/v1/healthz"
echo ""
echo "管理员账号:"
echo "  用户名: admin"
echo "  密码: CHANGE_ME_ADMIN_PASS"
echo "  ⚠ 首次登录必须修改密码"
echo ""
echo "常用命令:"
echo "  查看日志: tail -f $NAS_CODE_DIR/logs/backend.log"
echo "  停止服务: kill \$(cat $NAS_CODE_DIR/backend.pid) && kill \$(cat $NAS_CODE_DIR/web.pid)"
echo "  重启后端: kill \$(cat $NAS_CODE_DIR/backend.pid) && $NAS_CODE_DIR/code/backend/venv/bin/python $NAS_CODE_DIR/code/backend/manage.py runserver 0.0.0.0:8000"
echo ""
echo "数据目录:"
echo "  MySQL: $NAS_CODE_DIR/mysql_data"
echo "  MongoDB: $NAS_CODE_DIR/mongo_data"
echo "  日志: $NAS_CODE_DIR/logs"
echo "=========================================="
