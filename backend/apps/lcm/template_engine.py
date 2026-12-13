"""合同模板上传校验（纯函数，无请求状态）。

占位符语法（两种都识别）：{{table.attribute}} / ${table.attribute}
table 必须是合同套打核心表，attribute 必须是该表的真实字段（数据库 table.attribute）。
.docx 正文用标准库 zipfile + ElementTree 读取，无需 python-docx 依赖。
"""
from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET

from apps.core.errors import ApiError, Invalid

from .models import Agent, BankAccount, Building, Contract, Entity, Tenant, Unit

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_SIZE = 15 * 1024 * 1024
W_T = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
TOKEN_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}|\$\{\s*([^{}]+?)\s*\}")
FIELD_RE = re.compile(r"^([a-z][a-z0-9_]*)\.([a-z][a-z0-9_]*)$")

# 合同套打核心表：占位符的表名 → Django 模型
CORE_TABLES = {
    "contract": Contract,
    "tenant": Tenant,
    "agent": Agent,
    "entity": Entity,
    "bank_account": BankAccount,
    "unit": Unit,
    "building": Building,
}


def _model_fields(model) -> list[str]:
    """外键同时允许模型字段名（tenant）与数据库列名（tenant_id）。"""
    out = []
    for f in model._meta.concrete_fields:
        out.append(f.name)
        if f.attname != f.name:
            out.append(f.attname)
    return sorted(set(out))


def allowed_fields() -> dict[str, list[str]]:
    """前端可展示的可用占位符白名单。"""
    return {name: _model_fields(model) for name, model in CORE_TABLES.items()}


def docx_text(data: bytes) -> str:
    """从 .docx 的正文 / 页眉 / 页脚中提取可见文本。"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist()
                     if n == "word/document.xml"
                     or ((n.startswith("word/header") or n.startswith("word/footer")) and n.endswith(".xml"))]
            if "word/document.xml" not in names:
                raise Invalid("不是有效的 Word .docx 文档（缺少正文 word/document.xml）")
            parts = []
            for n in names:
                root = ET.fromstring(z.read(n))
                parts.append("".join((e.text or "") for e in root.iter(W_T)))
            return "\n".join(parts)
    except ApiError:
        raise
    except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError):
        raise Invalid("文件不是有效的 Word .docx 文档，无法解析内容")


def extract_tokens(text: str) -> list[str]:
    """按出现顺序提取占位符内容（去重）。"""
    out: list[str] = []
    for m in TOKEN_RE.finditer(text or ""):
        token = (m.group(1) or m.group(2) or "").strip()
        if token and token not in out:
            out.append(token)
    return out


def validate_template_file(filename: str, data: bytes) -> dict:
    """上传闸门：Word .docx + 全部占位符合法（且至少一个）才允许入库。

    不合格抛 Invalid（details 逐条列出非法占位符），调用方不得写入 docstore 或数据库。
    """
    if not filename or not filename.lower().endswith(".docx"):
        raise Invalid("仅支持 Word .docx 文档，旧版 .doc 及其他格式不可入库")
    if not data:
        raise Invalid("文件为空")
    if len(data) > MAX_SIZE:
        raise Invalid("文件超过 15MB 上限")

    tokens = extract_tokens(docx_text(data))
    if not tokens:
        raise Invalid("未检测到占位符：文档中须包含 {{table.attribute}} 或 ${table.attribute} 格式的占位符")

    fields_map = allowed_fields()
    parsed, bad = [], []
    for token in tokens:
        m = FIELD_RE.match(token)
        reason = None
        if not m:
            reason = "占位符格式须为 table.attribute（如 contract.contract_no）"
        else:
            table, attr = m.group(1), m.group(2)
            if table not in fields_map:
                reason = f"未知数据表 {table}"
            elif attr not in fields_map[table]:
                reason = f"{table} 表无字段 {attr}"
            else:
                parsed.append({"token": token, "table": table, "attribute": attr})
        if reason:
            bad.append({"token": token, "reason": reason})
    if bad:
        raise Invalid("占位符校验未通过，文件不予入库", bad)
    return {"placeholders": parsed}
