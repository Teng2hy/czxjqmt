"""用户体验 API路由 — 新手引导/快捷键."""
from __future__ import annotations

from fastapi import APIRouter

from ..services.user_experience import get_guide_steps, get_shortcuts
from ..schemas.common import ApiResponse

router = APIRouter(prefix="/ux", tags=["user-experience"])


@router.get("/guide/steps")
async def list_guide_steps():
    """获取新手引导步骤."""
    return ApiResponse(data=get_guide_steps())


@router.get("/shortcuts")
async def list_shortcuts():
    """获取快捷键列表."""
    return ApiResponse(data=get_shortcuts())
