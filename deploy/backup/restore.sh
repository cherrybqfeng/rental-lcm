#!/usr/bin/env bash
# 恢复（手动、在离线/受控环境执行）：
#   age -d -i key.txt rental-daily-XXXX.tar.age | tar -x -C /tmp/restore
#   cd /tmp/restore && sha256sum -c SHA256SUMS
#   ./restore.sh /tmp/restore
# 恢复后必须执行「三总数核对」（合同份数 / 面积合计 / 月租金合计）并留痕。
set -euo pipefail
DIR="${1:?用法: restore.sh <解压目录>}"
( cd "$DIR" && sha256sum -c SHA256SUMS )
read -r -p "将覆盖目标库 ${MYSQL_DB} 与 MongoDB，输入 RESTORE 确认: " ok
[ "$ok" = "RESTORE" ] || { echo "已取消"; exit 1; }
gunzip -c "$DIR/mysql.sql.gz" | mysql -h "$MYSQL_HOST" -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DB"
mongorestore --uri="$MONGO_URL" --archive="$DIR/mongo.archive" --gzip --drop
echo "恢复完成：请立即做三总数核对。"
