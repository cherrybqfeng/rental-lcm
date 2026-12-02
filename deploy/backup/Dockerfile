FROM alpine:3.20
RUN apk add --no-cache mariadb-client mongodb-tools age tzdata bash coreutils
COPY backup.sh /usr/local/bin/backup.sh
COPY restore.sh /usr/local/bin/restore.sh
COPY crontab /etc/crontabs/root
RUN chmod +x /usr/local/bin/*.sh
# 容器启动时先备份一次（验证配置），再进入 cron
CMD ["sh", "-c", "/usr/local/bin/backup.sh hourly; exec crond -f -l 8"]
