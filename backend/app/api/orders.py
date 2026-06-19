"""Orders API — full CRUD + execution endpoints.

Supports:
- List orders (paginated)
- Create and submit order (through execution pipeline)
- Cancel order
- Sync order status
- SSE real-time ticker stream
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Order, OrderIntent
from app.schemas import ApiResponse, PaginatedResponse, OrderOut, OrderCreate, OrderIntentCreate
from app.services.execution import ExecutionService, ExecutionError
from app.services.sse_market import sse_manager, get_ticker_cache

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/orders", response_model=ApiResponse[PaginatedResponse[OrderOut]])
async def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    account_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List orders with optional filtering."""
    offset = (page - 1) * page_size
    q = select(Order)
    count_q = select(func.count()).select_from(Order)

    if status:
        q = q.where(Order.status == status)
        count_q = count_q.where(Order.status == status)
    if account_id:
        q = q.where(Order.account_id == account_id)
        count_q = count_q.where(Order.account_id == account_id)

    total_q = await db.execute(count_q)
    total = total_q.scalar() or 0

    result = await db.execute(q.order_by(Order.created_at.desc()).offset(offset).limit(page_size))
    orders = result.scalars().all()

    return ApiResponse(data=PaginatedResponse(
        data=[OrderOut.model_validate(o) for o in orders],
        total=total, page=page, page_size=page_size,
    ))


@router.post("/orders", response_model=ApiResponse[OrderOut], status_code=201)
async def create_order(body: OrderCreate, db: AsyncSession = Depends(get_db)):
    """Create and submit a new order through the execution pipeline.

    Full flow: OrderIntent → Risk → Precision → Submit → Order
    """
    svc = ExecutionService(db)
    try:
        order = await svc.submit_order(
            strategy_id=body.strategy_id,
            account_id=body.account_id or "",
            symbol=body.symbol,
            side=body.side,
            order_type=body.order_type,
            quantity=body.quantity,
            price=body.price,
            is_paper=body.is_paper,
        )
        await db.commit()
        return ApiResponse(data=OrderOut.model_validate(order))
    except ExecutionError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error("Order creation failed: %s", e)
        raise HTTPException(status_code=500, detail=f"订单创建失败: {str(e)}")


@router.post("/orders/intent", response_model=ApiResponse[dict])
async def create_intent(body: OrderIntentCreate, db: AsyncSession = Depends(get_db)):
    """Create an order intent (pre-risk evaluation)."""
    intent = OrderIntent(
        strategy_id=body.strategy_id,
        account_id=body.account_id or "",
        symbol=body.symbol,
        side=body.side,
        order_type=body.order_type,
        quantity=body.quantity,
        price=body.price,
    )
    db.add(intent)
    await db.commit()

    return ApiResponse(data={
        "id": intent.id,
        "symbol": intent.symbol,
        "side": intent.side,
        "risk_status": intent.risk_status,
    })


@router.delete("/orders/{order_id}/cancel", response_model=ApiResponse[OrderOut])
async def cancel_order(order_id: str, db: AsyncSession = Depends(get_db)):
    """Cancel an existing order."""
    svc = ExecutionService(db)
    try:
        order = await svc.cancel_order(order_id)
        await db.commit()
        return ApiResponse(data=OrderOut.model_validate(order))
    except ExecutionError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/orders/{order_id}/sync", response_model=ApiResponse[OrderOut])
async def sync_order(order_id: str, db: AsyncSession = Depends(get_db)):
    """Sync a single order's status from the exchange."""
    svc = ExecutionService(db)
    try:
        order = await svc.sync_order_status(order_id)
        await db.commit()
        return ApiResponse(data=OrderOut.model_validate(order))
    except ExecutionError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/orders/sync-all", response_model=ApiResponse[list[dict]])
async def sync_all_orders(account_id: str, db: AsyncSession = Depends(get_db)):
    """Sync all pending orders for an account."""
    svc = ExecutionService(db)
    try:
        results = await svc.sync_all_pending_orders(account_id)
        await db.commit()
        return ApiResponse(data=results)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# ------------------------------------------------------------------
# SSE Real-time ticker stream
# ------------------------------------------------------------------

@router.get("/orders/ticker-stream")
async def ticker_stream(symbol: str = "BTC/USDT", exchange: str = "gate"):
    """SSE endpoint for real-time ticker updates.

    Usage:
      GET /api/orders/ticker-stream?symbol=BTC/USDT&exchange=gate

    Returns Server-Sent Events with ticker data.
    """
    # Start polling if not already running
    await sse_manager.start_polling([symbol], exchange)

    queue = sse_manager.subscribe(symbol)

    async def event_generator():
        try:
            while True:
                try:
                    # Wait for data with timeout
                    data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"data: {json.dumps(data)}\n\n"
                except asyncio.TimeoutError:
                    # Send keepalive
                    yield f": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            sse_manager.unsubscribe(symbol, queue)
            # Stop polling if no more clients
            if sse_manager.client_count == 0:
                await sse_manager.stop_polling()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/orders/ticker", response_model=ApiResponse[dict])
async def get_cached_ticker(symbol: str = "BTC/USDT"):
    """Get cached ticker data for a symbol."""
    cache = get_ticker_cache()
    data = cache.get(symbol)
    if data is None:
        return ApiResponse(data=None, error="No cached data for this symbol")
    return ApiResponse(data=data)
