"""API 开放平台路由"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas.common import ApiResponse
from app.services.open_api import open_api_service

router = APIRouter(prefix="/open", tags=["Open API"])


# ─── API 密钥管理 ──────────────────────────────────────────

@router.get("/keys")
async def list_api_keys(db: AsyncSession = Depends(get_db)):
    """列出所有API密钥"""
    keys = await open_api_service.list_keys(db)
    return ApiResponse(data=keys)


@router.post("/keys")
async def create_api_key(
    name: str = Query(..., description="密钥名称"),
    permissions: dict | None = None,
    ip_whitelist: list | None = None,
    rate_limit: int = Query(60, description="频率限制(次/分钟)"),
    db: AsyncSession = Depends(get_db),
):
    """创建API密钥（secret只返回一次）"""
    data = await open_api_service.create_key(db, name, permissions, ip_whitelist, rate_limit)
    return ApiResponse(data=data)


@router.patch("/keys/{key_id}")
async def update_api_key(
    key_id: str,
    name: str | None = None,
    permissions: dict | None = None,
    ip_whitelist: list | None = None,
    rate_limit: int | None = None,
    db: AsyncSession = Depends(get_db),
):
    """更新API密钥配置"""
    data = {}
    if name is not None:
        data["name"] = name
    if permissions is not None:
        data["permissions"] = permissions
    if ip_whitelist is not None:
        data["ip_whitelist"] = ip_whitelist
    if rate_limit is not None:
        data["rate_limit"] = rate_limit
    result = await open_api_service.update_key(db, key_id, data)
    if not result:
        return ApiResponse(error="密钥不存在")
    return ApiResponse(data=result)


@router.delete("/keys/{key_id}")
async def revoke_api_key(key_id: str, db: AsyncSession = Depends(get_db)):
    """吊销API密钥"""
    ok = await open_api_service.revoke_key(db, key_id)
    if not ok:
        return ApiResponse(error="密钥不存在")
    return ApiResponse(data={"revoked": True})


# ─── API 文档信息 ──────────────────────────────────────────

@router.get("/docs")
async def api_docs():
    """API 文档概览"""
    return ApiResponse(data={
        "version": "v1",
        "base_url": "/api",
        "auth": {
            "type": "API Key",
            "header": "X-API-Key",
            "description": "在请求头中添加 X-API-Key 字段"
        },
        "endpoints": {
            "market": {
                "GET /api/market/ticker": "获取实时行情",
                "GET /api/market/klines": "获取K线数据",
            },
            "account": {
                "GET /api/accounts": "获取账户列表",
                "GET /api/fund/overview/{id}": "获取资金总览",
                "GET /api/positions": "获取持仓列表",
            },
            "trading": {
                "POST /api/orders": "提交订单",
                "DELETE /api/orders/{id}/cancel": "取消订单",
                "GET /api/orders": "获取订单列表",
            },
            "strategy": {
                "GET /api/strategies": "获取策略列表",
                "GET /api/strategies/templates": "获取策略模板",
                "POST /api/strategy-instances": "创建策略实例",
            },
            "performance": {
                "GET /api/performance/portfolio": "绩效归因",
                "GET /api/performance/strategy-contribution": "策略贡献度",
            },
        },
        "rate_limits": {
            "default": "60 requests/minute",
            "description": "可在API密钥配置中自定义"
        },
        "error_codes": {
            "401": "API Key 无效或已过期",
            "403": "权限不足",
            "429": "请求频率超限",
            "500": "服务器内部错误",
        },
    })


@router.get("/status")
async def api_status():
    """API 服务状态"""
    return ApiResponse(data={
        "status": "running",
        "version": "1.0.0",
        "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    })
