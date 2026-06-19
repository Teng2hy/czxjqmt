"""Paper trading API."""
from __future__ import annotations

from fastapi import APIRouter

from app.paper import get_paper_broker
from app.schemas import (
    ApiResponse, PaperOrderOut, PaperOrderRequest, PaperPositionOut, PaperStateOut,
)

router = APIRouter()


@router.get("/paper", response_model=ApiResponse[PaperStateOut])
async def get_paper_state():
    broker = get_paper_broker()
    state = await broker.get_state()
    return ApiResponse(data=PaperStateOut(
        positions=[PaperPositionOut.model_validate(p) for p in state["positions"]],
        orders=[PaperOrderOut.model_validate(o) for o in state["orders"]],
        balance=state["balance"],
    ))


@router.post("/paper/orders", response_model=ApiResponse[PaperOrderOut], status_code=201)
async def create_paper_order(body: PaperOrderRequest):
    broker = get_paper_broker()
    order = await broker.submit_order(
        symbol=body.symbol,
        side=body.side,
        order_type=body.order_type,
        quantity=body.quantity,
        price=body.price,
        strategy_id=body.strategy_id or "manual",
    )
    return ApiResponse(data=PaperOrderOut.model_validate({
        "id": order.id,
        "intent_id": order.intent_id,
        "strategy_id": order.strategy_id,
        "account_id": order.account_id,
        "exchange_order_id": order.exchange_order_id,
        "symbol": order.symbol,
        "side": order.side,
        "order_type": order.order_type,
        "quantity": str(order.quantity),
        "price": str(order.price),
        "filled_quantity": str(order.filled_quantity),
        "avg_fill_price": str(order.avg_fill_price),
        "fee": str(order.fee),
        "status": order.status,
        "error_message": order.error_message,
        "is_paper": order.is_paper,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
    }))


@router.post("/paper/reset", response_model=ApiResponse[dict])
async def reset_paper():
    from app.core.config import get_settings
    from app.paper import PaperBroker
    import app.paper as paper_module

    settings = get_settings()
    paper_module._broker = PaperBroker(
        initial_balance=settings.paper_initial_balance,
        taker_fee=settings.paper_fee_rate,
    )
    return ApiResponse(data={"message": "Paper trading reset", "balance": settings.paper_initial_balance})
