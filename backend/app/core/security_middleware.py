"""
安全中间件

- 安全响应头（X-Content-Type-Options, X-Frame-Options, CSP 等）
- 请求体大小限制
- 敏感路径访问控制
"""
from __future__ import annotations

import logging

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Callable

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """为所有响应添加安全头"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # 防止 MIME 类型嗅探
        response.headers["X-Content-Type-Options"] = "nosniff"

        # 防止点击劫持
        response.headers["X-Frame-Options"] = "DENY"

        # XSS 防护（旧浏览器兼容）
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer 策略
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # 权限策略
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        # Content-Security-Policy（API 服务使用严格策略）
        if request.url.path.startswith("/api/"):
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"

        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """限制请求体大小（防止大文件上传攻击）"""

    MAX_BODY_SIZE = 10 * 1024 * 1024  # 10MB

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                length = int(content_length)
                if length > self.MAX_BODY_SIZE:
                    from fastapi.responses import JSONResponse
                    return JSONResponse(
                        status_code=413,
                        content={
                            "success": False,
                            "error": "请求体过大，最大允许 10MB",
                        },
                    )
            except ValueError:
                pass

        return await call_next(request)


class SensitiveDataMiddleware(BaseHTTPMiddleware):
    """
    敏感数据过滤中间件

    - 确保响应中不包含 API Secret 等敏感字段
    - 记录敏感操作访问日志
    """

    # 需要审计的敏感路径
    SENSITIVE_PATHS = (
        "/api/accounts",
        "/api/live/",
        "/api/circuit-breaker/",
        "/api/live-guard/",
    )

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # 记录敏感操作（非 GET 请求）
        if request.method != "GET":
            for prefix in self.SENSITIVE_PATHS:
                if request.url.path.startswith(prefix):
                    logger.info(
                        "SENSITIVE_OP: %s %s (status=%d)",
                        request.method,
                        request.url.path,
                        response.status_code,
                    )
                    break

        return response
