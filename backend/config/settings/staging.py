"""预发布（test 环境）：与生产同构，使用真实 MySQL + MongoDB，但数据为脱敏/演示数据。"""
from .prod import *  # noqa

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")  # noqa: F405
