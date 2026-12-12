#!/usr/bin/env bash
# 首次在 NAS 上准备目录与权限（只需执行一次）。
#   ./scripts/bootstrap-nas.sh /volume1/rental
set -euo pipefail
ROOT="${1:?NAS 数据根目录，如 /volume1/rental}"
for d in prod/mysql prod/mongo test/mysql test/mongo backups-prod; do
  mkdir -p "$ROOT/$d"
done
chmod 700 "$ROOT/prod" "$ROOT/test" "$ROOT/backups-prod"
echo "目录已创建：$ROOT"
echo "下一步：复制 env/*.env.example 为 env/prod.env、env/test.env 并填写；然后 ./scripts/deploy.sh test staging"
