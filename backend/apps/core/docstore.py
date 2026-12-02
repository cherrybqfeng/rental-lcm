"""MongoDB 文档存储：合同扫描件 / 附件。MySQL `document` 表只存元数据（路径 + SHA-256）。

文件二进制放 MongoDB（单文档 ≤ 16MB，扫描件足够；更大请拆分或改 GridFS）。
"""
import hashlib
import uuid
from functools import lru_cache

from django.conf import settings


@lru_cache(maxsize=1)
def _db():
    url = settings.MONGO_URL
    if url.startswith("mongomock://"):
        import mongomock

        return mongomock.MongoClient()[settings.MONGO_DB]
    from pymongo import MongoClient

    return MongoClient(url, serverSelectionTimeoutMS=3000)[settings.MONGO_DB]


def put(data: bytes, filename: str, mime: str) -> dict:
    sha = hashlib.sha256(data).hexdigest()
    ref = uuid.uuid4().hex
    _db()["files"].insert_one({"_id": ref, "filename": filename, "mime": mime, "sha256": sha,
                               "size": len(data), "data": data})
    return {"ref": ref, "sha256": sha, "size": len(data)}


def get(ref: str) -> dict | None:
    return _db()["files"].find_one({"_id": ref})


def verify(ref: str) -> bool:
    doc = get(ref)
    return bool(doc) and hashlib.sha256(doc["data"]).hexdigest() == doc["sha256"]


def ping() -> bool:
    try:
        _db().command("ping") if not settings.MONGO_URL.startswith("mongomock") else None
        return True
    except Exception:
        return False
