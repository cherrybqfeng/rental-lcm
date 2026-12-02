#!/usr/bin/env bash
# 备份：MySQL 逻辑全量 + MongoDB 归档，打包后用 age 公钥加密，再按份数滚动保留。
# 私钥只在异地离线保管；服务器上只有公钥，所以被入侵的 NAS 无法解密历史备份。
set -euo pipefail

KIND="${1:-hourly}"                       # hourly | daily
DEST="/backups/${KIND}"
RETAIN="${BACKUP_RETAIN:-100}"
TS="$(date +%Y%m%d-%H%M%S)"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

if [ -z "${BACKUP_AGE_RECIPIENT:-}" ]; then
  echo "BACKUP_AGE_RECIPIENT 未设置：拒绝生成未加密备份" >&2; exit 1
fi
mkdir -p "$DEST"

# 1) MySQL：单事务一致性快照
mysqldump -h "$MYSQL_HOST" -uroot -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --routines --triggers --hex-blob --default-character-set=utf8mb4 \
  "$MYSQL_DB" | gzip > "$WORK/mysql.sql.gz"

# 2) MongoDB：归档（含合同扫描件）
mongodump --uri="$MONGO_URL" --archive="$WORK/mongo.archive" --gzip

# 3) 清单 + 校验和（恢复时先验）
( cd "$WORK" && sha256sum mysql.sql.gz mongo.archive > SHA256SUMS && date -Is > TAKEN_AT )

# 4) 打包 + 加密
OUT="$DEST/rental-${KIND}-${TS}.tar.age"
tar -C "$WORK" -cf - . | age -r "$BACKUP_AGE_RECIPIENT" -o "$OUT"
test -s "$OUT"

# 5) 滚动保留 RETAIN 份（只删本类型最旧的）
ls -1t "$DEST"/rental-${KIND}-*.tar.age | tail -n +$((RETAIN + 1)) | xargs -r rm -f
echo "[$(date -Is)] backup ok: $OUT ($(du -h "$OUT" | cut -f1)); kept=$(ls "$DEST" | wc -l)"
