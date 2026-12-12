#!/usr/bin/env bash
# NAS 局域网手动更新脚本
# 用法：./scripts/update-local.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "=== Rental LCM 局域网部署更新 ==="
echo ""

# 1. 备份现有数据
echo "[1/5] 备份现有数据..."
BACKUP_DIR="/volume1/docker/rental-lcm/backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"
if [ -d "/volume1/docker/rental-lcm/mysql" ]; then
    cp -r /volume1/docker/rental-lcm/mysql "$BACKUP_DIR/" 2>/dev/null || true
fi
if [ -d "/volume1/docker/rental-lcm/mongo" ]; then
    cp -r /volume1/docker/rental-lcm/mongo "$BACKUP_DIR/" 2>/dev/null || true
fi
echo "备份完成: $BACKUP_DIR"

# 2. 停止现有服务
echo ""
echo "[2/5] 停止现有服务..."
docker compose -f docker-compose.local.yml down

# 3. 重新构建镜像
echo ""
echo "[3/5] 重新构建镜像..."
docker compose -f docker-compose.local.yml build --no-cache backend web

# 4. 启动服务
echo ""
echo "[4/5] 启动服务..."
docker compose -f docker-compose.local.yml up -d

# 5. 执行数据库迁移
echo ""
echo "[5/5] 执行数据库迁移..."
sleep 5  # 等待数据库就绪
docker compose -f docker-compose.local.yml exec -T backend python manage.py migrate --noinput || true

# 健康检查
echo ""
echo "=== 健康检查 ==="
for i in {1..12}; do
    if docker compose -f docker-compose.local.yml exec -T backend curl -fsS http://127.0.0.1:8000/api/v1/healthz >/dev/null 2>&1; then
        echo "✓ 后端服务正常"
        break
    fi
    sleep 5
done

echo ""
echo "=== 部署完成 ==="
echo "访问地址："
echo "  前端: http://<NAS_IP>"
echo "  后端: http://<NAS_IP>:8000"
echo ""
echo "如需创建管理员账号，执行："
echo "  docker compose -f docker-compose.local.yml exec backend python manage.py shell"
echo ""
echo "查看日志："
echo "  docker compose -f docker-compose.local.yml logs -f"
