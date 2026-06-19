"""Orders API — full CRUD + execution endpoints.

Supports:
- List orders (paginated, filterable)
- Create and submit order (through execution pipeline)
- Batch create/cancel orders
- Cancel order
- Sync order status
- Order timeout/retry handling
- SSE real-time ticker stream
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Order, OrderIntent
from app.schemas import (
    ApiResponse, PaginatedResponse, OrderOut, OrderCreate, OrderIntentCreate,
    BatchOrderCreate, BatchCancelRequest, BatchCancelResult, OrderCancelResult,
)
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
    symbol: str | None = None,
    side: str | None = None,
    strategy_id: str | None = None,
    is_paper: bool | None = None,
    start_date: str | None = None,  # ISO format: 2024-01-01
    end_date: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List orders with comprehensive filtering."""
    offset = (page - 1) * page_size
    q = select(Order)
    count_q = select(func.count()).select_from(Order)

    conditions = []
    if status:
        conditions.append(Order.status == status)
    if account_id:
        conditions.append(Order.account_id == account_id)
    if symbol:
        conditions.append(Order.symbol == symbol)
    if side:
        conditions.append(Order.side == side)
    if strategy_id:
        conditions.append(Order.strategy_id == strategy_id)
    if is_paper is not None:
        conditions.append(Order.is_paper == is_paper)
    if start_date:
        try:
            sd = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
            conditions.append(Order.created_at >= sd)
        except ValueError:
            pass
    if end_date:
        try:
            ed = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc) + timedelta(days=1)
            conditions.append(Order.created_at < ed)
        except ValueError:
            pass

    if conditions:
        combined = and_(*conditions)
        q = q.where(combined)
        count_q = count_q.where(combined)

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


@router.post("/orders/batch", response_model=ApiResponse[list[OrderOut]], status_code=201)
async def batch_create_orders(body: BatchOrderCreate, db: AsyncSession = Depends(get_db)):
    """Create multiple orders at once (e.g. for grid strategies).

    Each order goes through the full execution pipeline.
    """
    svc = ExecutionService(db)
    results = []
    errors = []

    for i, item in enumerate(body.orders):
        try:
            order = await svc.submit_order(
                strategy_id=body.strategy_id,
                account_id=body.account_id or "",
                symbol=item.symbol,
                side=item.side,
                order_type=item.order_type,
                quantity=item.quantity,
                price=item.price,
                is_paper=body.is_paper,
            )
            results.append(order)
        except (ExecutionError, Exception) as e:
            logger.warning("Batch order %d failed: %s", i, e)
            errors.append({"index": i, "symbol": item.symbol, "error": str(e)})

    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"批量下单提交失败: {str(e)}")

    return ApiResponse(data={
        "orders": [OrderOut.model_validate(o) for o in results],
        "errors": errors,
        "total": len(body.orders),
        "success": len(results),
        "failed": len(errors),
    })


@router.post("/orders/batch-cancel", response_model=ApiResponse[BatchCancelResult])
async def batch_cancel_orders(body: BatchCancelRequest, db: AsyncSession = Depends(get_db)):
    """Cancel multiple orders at once."""
    svc = ExecutionService(db)
    cancelled = 0
    failed = 0
    results = []

    for order_id in body.order_ids:
        try:
            order = await svc.cancel_order(order_id)
            cancelled += 1
            results.append(OrderCancelResult(id=order_id, status=order.status, message="已撤销"))
        except Exception as e:
            failed += 1
            results.append(OrderCancelResult(id=order_id, status="error", message=str(e)))

    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    return ApiResponse(data=BatchCancelResult(
        total=len(body.order_ids), cancelled=cancelled, failed=failed, results=results,
    ))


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


@router.post("/orders/{order_id}/retry", response_model=ApiResponse[OrderOut])
async def retry_order(order_id: str, db: AsyncSession = Depends(get_db)):
    """Retry a failed order (only for specific error types: timeout, network)."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    retryable_statuses = ["rejected", "error", "expired"]
    if order.status not in retryable_statuses:
        raise HTTPException(status_code=400, detail=f"订单状态 {order.status} 不可重试")

    retryable_errors = ["timeout", "network", "connection", "rate_limit", "temporary"]
    error_msg = (order.error_message or "").lower()
    if not any(e in error_msg for e in retryable_errors):
        raise HTTPException(status_code=400, detail="此错误类型不可重试，仅支持网络/超时类错误")

    svc = ExecutionService(db)
    try:
        new_order = await svc.submit_order(
            strategy_id=order.strategy_id,
            account_id=order.account_id or "",
            symbol=order.symbol,
            side=order.side,
            order_type=order.order_type,
            quantity=order.quantity,
            price=order.price,
            is_paper=order.is_paper,
        )
        await db.commit()
        return ApiResponse(data=OrderOut.model_validate(new_order))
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


@router.post("/orders/timeout-check", response_model=ApiResponse[dict])
async def check_order_timeouts(
    max_age_minutes: int = Query(30, ge=1, description="Max age in minutes for pending orders"),
    account_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Check and mark timed-out orders (pending orders older than max_age_minutes)."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=max_age_minutes)

    q = select(Order).where(
        and_(
            Order.status.in_(["pending", "submitted"]),
            Order.created_at < cutoff,
            Order.is_paper == False,
        )
    )
    if account_id:
        q = q.where(Order.account_id == account_id)

    result = await db.execute(q)
    timed_out = result.scalars().all()

    marked = 0
    for order in timed_out:
        order.status = "expired"
        order.error_message = f"Order timed out after {max_age_minutes} minutes"
        order.updated_at = datetime.now(timezone.utc)
        marked += 1

    if marked > 0:
        await db.commit()

    return ApiResponse(data={
        "checked": True,
        "timed_out": marked,
        "cutoff_minutes": max_age_minutes,
    })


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
                    data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"data: {json.dumps(data)}\n\n"
                except asyncio.TimeoutError:
                    yield f": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            sse_manager.unsubscribe(symbol, queue)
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
