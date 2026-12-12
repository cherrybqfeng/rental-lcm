#!/usr/bin/env bash
# 在 NAS 上升级一个环境（拉式部署：GitHub 无需任何 NAS 凭据）。
#   ./scripts/deploy.sh prod v1.0.1
#   ./scripts/deploy.sh test staging
# 步骤：备份 → 拉镜像 → 迁移 → 重启 → 健康检查 → 失败则回滚到上一个标签。
set -euo pipefail
ENV_NAME="${1:?env: prod|test}"; TAG="${2:?image tag}"
cd "$(dirname "$0")/.."
ENV_FILE="env/${ENV_NAME}.env"; COMPOSE="docker-compose.${ENV_NAME}.yml"
[ -f "$ENV_FILE" ] || { echo "缺少 $ENV_FILE"; exit 1; }
DC="docker compose --env-file $ENV_FILE -f $COMPOSE"

PREV="$(grep '^IMAGE_TAG=' "$ENV_FILE" | cut -d= -f2)"
echo "[1/6] 升级前备份"
if [ "$ENV_NAME" = prod ]; then $DC exec -T backup /usr/local/bin/backup.sh daily; fi

echo "[2/6] 拉取镜像 $TAG"
sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=${TAG}/" "$ENV_FILE"
$DC pull backend web

echo "[3/6] 数据库迁移"
$DC run --rm -T backend python manage.py migrate --noinput
$DC run --rm -T backend python manage.py seed_rbac   # 幂等：只补齐角色/权限

echo "[4/6] 重启服务"
$DC up -d --remove-orphans

echo "[5/6] 健康检查（最多 90 秒）"
for i in $(seq 1 18); do
  if $DC exec -T backend curl -fsS http://127.0.0.1:8000/api/v1/healthz >/dev/null 2>&1; then OK=1; break; fi
  sleep 5
done
if [ "${OK:-0}" != 1 ]; then
  echo "健康检查失败，回滚到 ${PREV}"
  sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=${PREV}/" "$ENV_FILE"
  $DC up -d
  echo "注意：已回滚镜像；若本次迁移改过表结构，需用升级前备份恢复数据库（见 docs/DEPLOY.md §回滚）"
  exit 1
fi
echo "[6/6] 完成：${ENV_NAME} 已升级到 ${TAG}。请做三总数核对并记录。"
