"""统一错误模型：{code, message, details[], request_id}。"""
import uuid

from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response


class ApiError(APIException):
    def __init__(self, code, message, http=status.HTTP_400_BAD_REQUEST, details=None):
        self.status_code = http
        self.code = code
        self.detail = message
        self.details = details or []


def Conflict(message, code="CONFLICT"):
    return ApiError(code, message, status.HTTP_409_CONFLICT)


def Illegal(message):
    return ApiError("STATE_ILLEGAL", message, status.HTTP_409_CONFLICT)


def Invalid(message, details=None):
    return ApiError("VALIDATION_FAILED", message, status.HTTP_422_UNPROCESSABLE_ENTITY, details)


_CODES = {400: "VALIDATION_FAILED", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND",
          405: "METHOD_NOT_ALLOWED", 409: "CONFLICT", 422: "VALIDATION_FAILED", 423: "LOCKED",
          429: "RATE_LIMITED"}


def exception_handler(exc, context):
    from rest_framework.views import exception_handler as drf_handler  # 延迟导入，避免与 DRF 循环依赖

    resp = drf_handler(exc, context)
    if resp is None:
        return None
    rid = uuid.uuid4().hex[:16]
    if isinstance(exc, ApiError):
        body = {"code": exc.code, "message": str(exc.detail), "details": exc.details, "request_id": rid}
    else:
        detail = resp.data.get("detail") if isinstance(resp.data, dict) else None
        details = []
        if isinstance(resp.data, dict) and "detail" not in resp.data:
            details = [{"field": k, "reason": str(v[0] if isinstance(v, list) else v)} for k, v in resp.data.items()]
        body = {"code": _CODES.get(resp.status_code, "ERROR"),
                "message": str(detail) if detail else "请求参数有误", "details": details, "request_id": rid}
    return Response(body, status=resp.status_code)
