#!/usr/bin/env python3
"""Rental-LCM 独立版启动器。

一键完成：初始化数据库 → 启动服务 → 打开浏览器。
打包为 exe 后可直接双击运行。
"""
import os
import sys
import threading
import webbrowser
import time
from pathlib import Path

# ── 确保 backend 目录在 sys.path 中 ──
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

# ── Django 初始化 ──
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.standalone")

# 首次运行创建管理员所需的凭据；允许外部环境变量覆盖。
# 仅用于本地独立版，密码建议在首次登录后修改。
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "CHANGE_ME_ADMIN_PASS")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402

# ── 常量 ──
HOST = "127.0.0.1"
PORT = 8000
DB_PATH = BASE_DIR = settings.BASE_DIR / "standalone.sqlite3"


def _init_database():
    """初始化 SQLite 数据库：migrate + seed_rbac（创建角色和管理员）"""
    print("[1/3] 初始化数据库...")

    # 运行迁移
    call_command("migrate", "--run-syncdb", verbosity=0)

    # 创建角色和管理员（使用 seed_rbac 命令）
    print("[2/3] 初始化角色和管理员...")
    call_command("seed_rbac", "--admin")


def _open_browser():
    """延迟打开浏览器，等服务启动"""
    if os.environ.get("RENTAL_LCM_NO_BROWSER") == "1":
        return
    time.sleep(2)
    url = f"http://{HOST}:{PORT}"
    print(f"[3/3] 打开浏览器: {url}")
    webbrowser.open(url)


def main():
    print("=" * 50)
    print("  Rental-LCM 写字楼租赁管理系统 (本地独立版)")
    print("=" * 50)
    print(f"  数据文件: {DB_PATH}")
    print(f"  前端静态: {settings.STATIC_ROOT}")
    print()

    # 初始化数据库
    _init_database()

    # 后台线程：延迟打开浏览器
    t = threading.Thread(target=_open_browser, daemon=True)
    t.start()

    # 启动 WSGI 服务器
    print(f"\n  服务运行在 http://{HOST}:{PORT}")
    print("  按 Ctrl+C 停止服务\n")

    try:
        from waitress import serve  # noqa: E402
        from django.core.wsgi import get_wsgi_application  # noqa: E402
        application = get_wsgi_application()
        serve(application, host=HOST, port=PORT, threads=8)
    except ImportError:
        print("Waitress 未安装，使用 Django 开发服务器（仅用于调试）...")
        from django.core.management import call_command  # noqa: E402
        call_command("runserver", f"{HOST}:{PORT}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n服务已停止。")
        sys.exit(0)
