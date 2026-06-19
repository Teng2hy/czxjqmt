"""Paper trading API."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.paper import get_paper_broker
from app.schemas import ApiResponse, PaperOrderRequest
from app.schemas.common import ApiResponse

router = APIRouter()


@router.get("/paper")
async def get_paper_state():
    broker = get_paper_broker()
    state = broker.get_state()
    # Map broker state to API-friendly format
    positions = []
    for p in state.get("positions", []):
        positions.append({
            "symbol": p.get("symbol", ""),
            "side": p.get("side", ""),
            "quantity": str(p.get("quantity", 0)),
            "entry_price": str(p.get("entry_price", 0)),
            "unrealized_pnl": str(p.get("unrealized_pnl", 0)),
            "stop_loss": str(p["stop_loss"]) if p.get("stop_loss") else None,
            "take_profit": str(p["take_profit"]) if p.get("take_profit") else None,
        })

    orders = []
    for o in state.get("open_orders", []):
        orders.append({
            "id": str(o.get("id", "")),
            "symbol": o.get("symbol", ""),
            "side": o.get("side", ""),
            "order_type": o.get("type", "market"),
            "quantity": str(o.get("quantity", 0)),
            "price": str(o["price"]) if o.get("price") else None,
            "status": o.get("status", ""),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    return ApiResponse(data={
        "positions": positions,
        "orders": orders,
        "balance": state.get("balance", 0),
        "initial_balance": state.get("initial_balance", 0),
        "realized_pnl": state.get("realized_pnl", 0),
        "total_commission": state.get("total_commission", 0),
    })


@router.post("/paper/orders", status_code=201)
async def create_paper_order(body: PaperOrderRequest):
    broker = get_paper_broker()
    order = broker.submit_order(
        symbol=body.symbol,
        side=body.side,
        order_type=body.order_type,
        quantity=body.quantity,
        price=body.price,
        strategy_id=body.strategy_id or "manual",
    )
    # Convert order object to dict
    result = {
        "id": str(getattr(order, "id", "")),
        "symbol": getattr(order, "symbol", ""),
        "side": getattr(order, "side", ""),
        "order_type": getattr(order, "order_type", "market"),
        "quantity": str(getattr(order, "quantity", 0)),
        "price": str(getattr(order, "price", "")) if getattr(order, "price", None) else None,
        "filled_quantity": str(getattr(order, "filled_quantity", 0)),
        "avg_fill_price": str(getattr(order, "avg_fill_price", "")) if getattr(order, "avg_fill_price", None) else None,
        "status": getattr(order, "status", ""),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return ApiResponse(data=result)


@router.post("/paper/reset")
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
