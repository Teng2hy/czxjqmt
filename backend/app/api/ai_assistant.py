"""AI智能策略助手 API路由 — SSE流式输出."""
from __future__ import annotations

import json
import logging
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..services.ai_assistant import ai_service
from ..schemas.common import ApiResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["ai-assistant"])


class StrategyGenerateRequest(BaseModel):
    description: str = Field(..., min_length=5, description="策略思路描述")


class StrategyOptimizeRequest(BaseModel):
    code: str = Field(..., min_length=10, description="策略代码")
    performance_data: Optional[dict] = None


class MarketAnalysisRequest(BaseModel):
    market_data: Optional[dict] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户消息")
    history: Optional[list[dict]] = Field(None, description="对话历史")
    context_data: Optional[dict] = None


@router.post("/generate-strategy")
async def generate_strategy(req: StrategyGenerateRequest):
    """自然语言生成策略（非流式）."""
    try:
        result = await ai_service.generate_strategy(req.description)
        return ApiResponse(data={"strategy": result})
    except Exception as e:
        logger.error(f"AI生成策略失败: {e}")
        return ApiResponse(error=f"生成策略失败: {str(e)}")


@router.post("/generate-strategy/stream")
async def generate_strategy_stream(req: StrategyGenerateRequest):
    """自然语言生成策略（SSE流式）."""
    async def event_stream():
        try:
            async for chunk in ai_service.generate_strategy_stream(req.description):
                yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            logger.error(f"AI流式生成策略失败: {e}")
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/optimize-strategy")
async def optimize_strategy(req: StrategyOptimizeRequest):
    """策略智能优化（非流式）."""
    try:
        result = await ai_service.optimize_strategy(req.code, req.performance_data)
        return ApiResponse(data={"suggestions": result})
    except Exception as e:
        logger.error(f"AI优化策略失败: {e}")
        return ApiResponse(error=f"优化策略失败: {str(e)}")


@router.post("/optimize-strategy/stream")
async def optimize_strategy_stream(req: StrategyOptimizeRequest):
    """策略智能优化（SSE流式）."""
    async def event_stream():
        try:
            async for chunk in ai_service.optimize_strategy_stream(req.code, req.performance_data):
                yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            logger.error(f"AI流式优化策略失败: {e}")
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/analyze-market")
async def analyze_market(req: MarketAnalysisRequest):
    """行情智能分析."""
    try:
        result = await ai_service.analyze_market(req.market_data)
        return ApiResponse(data={"analysis": result})
    except Exception as e:
        logger.error(f"AI行情分析失败: {e}")
        return ApiResponse(error=f"行情分析失败: {str(e)}")


@router.post("/chat")
async def chat(req: ChatRequest):
    """AI对话助手（非流式）."""
    try:
        result = await ai_service.chat(req.message, req.history, req.context_data)
        return ApiResponse(data={"reply": result})
    except Exception as e:
        logger.error(f"AI对话失败: {e}")
        return ApiResponse(error=f"对话失败: {str(e)}")


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """AI对话助手（SSE流式）."""
    async def event_stream():
        try:
            async for chunk in ai_service.chat_stream(req.message, req.history, req.context_data):
                yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            logger.error(f"AI流式对话失败: {e}")
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
