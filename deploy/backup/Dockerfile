FROM debian:bookworm-slim
# 用 Debian 而非 alpine：alpine 的 mariadb-client 不带 caching_sha2_password 插件，
# 连不上 MySQL 8.4（8.4 默认仅允许 caching_sha2_password，mysqldump 会报 1045）。
ENV DEBIAN_FRONTEND=noninteractive TZ=Asia/Shanghai
RUN apt-get update && apt-get install -y --no-install-recommends \
      default-mysql-client age bash coreutils tzdata cron curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# MongoDB 官方命令行工具（mongodump / mongorestore）
ARG MDT_VERSION=100.10.0
RUN curl -fsSL "https://fastdl.mongodb.org/tools/db/mongodb-database-tools-debian12-x86_64-${MDT_VERSION}.tgz" -o /tmp/mdt.tgz \
    && tar -xzf /tmp/mdt.tgz -C /tmp \
    && cp /tmp/mongodb-database-tools-*/bin/* /usr/local/bin/ \
    && rm -rf /tmp/mdt.tgz /tmp/mongodb-database-tools-* \
    && mongodump --version | head -1

COPY backup.sh /usr/local/bin/backup.sh
COPY restore.sh /usr/local/bin/restore.sh
COPY crontab /etc/cron.d/rental-backup
RUN chmod +x /usr/local/bin/backup.sh /usr/local/bin/restore.sh \
    && chmod 0644 /etc/cron.d/rental-backup

# 启动时先备份一次（验证配置可用），再进入 cron 前台运行
CMD ["bash", "-c", "/usr/local/bin/backup.sh hourly; exec cron -f"]
