"""文档存储：合同扫描件 / 附件。MySQL `document` 表只存元数据（路径 + SHA-256）。

文件二进制放 MongoDB（单文档 ≤ 16MB，扫描件足够；更大请拆分或改 GridFS）。
本地 standalone 模式用 mongomock，并把数据落到 backend/mongomock-files.json，
避免服务重启后元数据还在、文件内容丢失。
"""
import base64
import hashlib
import json
import uuid
from functools import lru_cache
from pathlib import Path

from django.conf import settings


@lru_cache(maxsize=1)
def _db():
    url = settings.MONGO_URL
    if url.startswith("mongomock://"):
        import mongomock

        return mongomock.MongoClient()[settings.MONGO_DB]
    from pymongo import MongoClient

    return MongoClient(url, serverSelectionTimeoutMS=3000)[settings.MONGO_DB]


def _persist_mock() -> bool:
    return bool(getattr(settings, "PERSIST_MOCK_DOCS", False)) and settings.MONGO_URL.startswith("mongomock")


def _mock_file() -> Path:
    return Path(settings.BASE_DIR) / "mongomock-files.json"


def _load_mock() -> list:
    p = _mock_file()
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save_mock(rows: list) -> None:
    _mock_file().write_text(json.dumps(rows), encoding="utf-8")


def put(data: bytes, filename: str, mime: str) -> dict:
    sha = hashlib.sha256(data).hexdigest()
    ref = uuid.uuid4().hex
    row = {"_id": ref, "filename": filename, "mime": mime, "sha256": sha,
           "size": len(data), "data": base64.b64encode(data).decode("ascii")}
    if _persist_mock():
        rows = _load_mock()
        rows.append(row)
        _save_mock(rows)
    else:
        _db()["files"].insert_one({**row, "data": data})
    return {"ref": ref, "sha256": sha, "size": len(data)}


def get(ref: str) -> dict | None:
    if _persist_mock():
        row = next((r for r in _load_mock() if r["_id"] == ref), None)
        if not row:
            return None
        return {**row, "data": base64.b64decode(row["data"])}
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
