#!/bin/bash
# 本地生产模式启动（无 Docker）
# 用法: ./scripts/quick-start-local-prod.sh

set -e

cd "$(dirname "$0")/.."

echo "=========================================="
echo "Rental-LCM 本地生产模式启动"
echo "=========================================="

# 找到 Python 3.13
PYTHON=$(which python3.13 2>/dev/null || find /Users/chiyuanwu/.workbuddy -name "python3.13" -type f 2>/dev/null | head -1)
if [ -z "$PYTHON" ]; then
    echo "错误: 未找到 Python 3.13"
    exit 1
fi
echo "Python: $PYTHON"

# 进入后端目录
cd backend

# 设置环境变量
export DJANGO_SETTINGS_MODULE=config.settings.standalone

# 执行数据库迁移
echo ""
echo "执行数据库迁移..."
"$PYTHON" manage.py migrate

# 初始化管理员
echo ""
echo "初始化管理员..."
"$PYTHON" manage.py shell -c "
from apps.accounts.models import User, Role
role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(name='系统管理员', is_system=True, description='系统内置管理员')
u = User.objects.filter(username='admin').first()
if not u:
    u = User.objects.create_user(username='admin', password='CHANGE_ME_ADMIN_PASS', name='系统管理员', main_role=role)
    u.status = '启用'
    u.must_change_password = False
    u.save()
    print('管理员已创建')
else:
    u.set_password('CHANGE_ME_ADMIN_PASS')
    u.status = '启用'
    u.must_change_password = False
    u.save()
    print('管理员密码已重置')
print('用户名: admin')
print('密码: CHANGE_ME_ADMIN_PASS')
"

echo ""
echo "=========================================="
echo "启动后端服务..."
echo "=========================================="
echo "后端地址: http://127.0.0.1:8000"
echo "前端请在另一个终端执行: cd frontend && npm run dev"
echo ""
echo "按 Ctrl+C 停止服务"
echo ""

exec "$PYTHON" manage.py runserver 127.0.0.1:8000
