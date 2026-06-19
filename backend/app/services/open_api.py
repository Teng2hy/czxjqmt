"""API 开放平台 — API密钥管理 + 权限控制"""
from __future__ import annotations

import hashlib
import logging
import secrets
import time
from typing import Any

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base

logger = logging.getLogger(__name__)


# ─── 数据库模型 ────────────────────────────────────────────

# 使用独立模型避免循环导入
from sqlalchemy import Column, String, Boolean, Integer, Float, DateTime, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, timezone


class OpenApiKey(Base):
    """开放平台API密钥"""
    __tablename__ = "open_api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    api_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    api_secret_hash: Mapped[str] = mapped_column(String(128))  # 只存hash
    permissions: Mapped[dict | None] = mapped_column(JSON, default={
        "read": True,    # 只读(行情/账户/持仓)
        "trade": False,  # 交易(下单/撤单)
        "withdraw": False,  # 提现(危险，默认关闭)
    })
    ip_whitelist: Mapped[list | None] = mapped_column(JSON, default=[])
    rate_limit: Mapped[int] = mapped_column(Integer, default=60)  # 次/分钟
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


# ─── 服务层 ────────────────────────────────────────────────

def _generate_api_key() -> str:
    """生成API Key: xj_live_xxxxx"""
    return f"xj_live_{secrets.token_hex(16)}"


def _generate_api_secret() -> str:
    """生成API Secret (明文只返回一次)"""
    return secrets.token_hex(32)


def _hash_secret(secret: str) -> str:
    """SHA-256 hash"""
    return hashlib.sha256(secret.encode()).hexdigest()


class OpenApiService:

    @staticmethod
    async def create_key(db: AsyncSession, name: str, permissions: dict | None = None,
                         ip_whitelist: list | None = None, rate_limit: int = 60) -> dict:
        """创建API密钥"""
        import uuid
        api_key = _generate_api_key()
        api_secret = _generate_api_secret()
        secret_hash = _hash_secret(api_secret)

        key = OpenApiKey(
            id=str(uuid.uuid4()),
            name=name,
            api_key=api_key,
            api_secret_hash=secret_hash,
            permissions=permissions or {"read": True, "trade": False, "withdraw": False},
            ip_whitelist=ip_whitelist or [],
            rate_limit=rate_limit,
        )
        db.add(key)
        await db.commit()
        await db.refresh(key)

        return {
            "id": key.id,
            "name": key.name,
            "api_key": api_key,
            "api_secret": api_secret,  # 只在创建时返回！
            "permissions": key.permissions,
            "rate_limit": key.rate_limit,
            "created_at": key.created_at.isoformat() if key.created_at else None,
        }

    @staticmethod
    async def list_keys(db: AsyncSession) -> list[dict]:
        """列出所有API密钥（不返回secret）"""
        result = await db.execute(select(OpenApiKey).order_by(OpenApiKey.created_at.desc()))
        keys = list(result.scalars().all())
        return [
            {
                "id": k.id,
                "name": k.name,
                "api_key": k.api_key[:10] + "..." + k.api_key[-4:],  # 掩码显示
                "permissions": k.permissions,
                "ip_whitelist": k.ip_whitelist,
                "rate_limit": k.rate_limit,
                "is_active": k.is_active,
                "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
                "created_at": k.created_at.isoformat() if k.created_at else None,
            }
            for k in keys
        ]

    @staticmethod
    async def revoke_key(db: AsyncSession, key_id: str) -> bool:
        """吊销API密钥"""
        result = await db.execute(select(OpenApiKey).where(OpenApiKey.id == key_id))
        key = result.scalar_one_or_none()
        if not key:
            return False
        key.is_active = False
        await db.commit()
        return True

    @staticmethod
    async def update_key(db: AsyncSession, key_id: str, data: dict) -> dict | None:
        """更新API密钥配置"""
        result = await db.execute(select(OpenApiKey).where(OpenApiKey.id == key_id))
        key = result.scalar_one_or_none()
        if not key:
            return None
        for field in ("name", "permissions", "ip_whitelist", "rate_limit"):
            if field in data:
                setattr(key, field, data[field])
        await db.commit()
        return {"id": key.id, "name": key.name}

    @staticmethod
    async def verify_key(db: AsyncSession, api_key: str, required_permission: str = "read") -> OpenApiKey | None:
        """验证API密钥"""
        result = await db.execute(
            select(OpenApiKey).where(
                and_(OpenApiKey.api_key == api_key, OpenApiKey.is_active == True)
            )
        )
        key = result.scalar_one_or_none()
        if not key:
            return None
        # 检查权限
        perms = key.permissions or {}
        if required_permission == "read" and not perms.get("read", True):
            return None
        if required_permission == "trade" and not perms.get("trade", False):
            return None
        if required_permission == "withdraw" and not perms.get("withdraw", False):
            return None
        # 更新最后使用时间
        key.last_used_at = datetime.now(timezone.utc)
        await db.commit()
        return key


open_api_service = OpenApiService()
