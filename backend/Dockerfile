FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

# mysqlclient 需要编译依赖；运行期只保留 libmariadb
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential pkg-config default-libmysqlclient-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements/ requirements/
ARG REQS=prod
RUN pip install -r requirements/${REQS}.txt

COPY . .
# 非 root 运行
RUN useradd -r -u 10001 app && chown -R app /app
USER app

ENV DJANGO_SETTINGS_MODULE=config.settings.prod
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://127.0.0.1:8000/api/v1/healthz || exit 1
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-"]
