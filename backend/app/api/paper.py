"""Paper trading API."""
from __future__ import annotations

from fastapi import APIRouter

from app.paper import get_paper_broker, PaperOrder, PaperPosition
from app.schemas import (
    ApiResponse, PaperOrderOut, PaperOrderRequest, PaperPositionOut, PaperStateOut,
)

router = APIRouter()


@router.get("/paper", response_model=ApiResponse[PaperStateOut])
async def get_paper_state():
    broker = get_paper_broker()
    state = broker.get_state()
    return ApiResponse(data=PaperStateOut(
        positions=[PaperPositionOut.model_validate(p) for p in state["positions"]],
        orders=[PaperOrderOut.model_validate(o) for o in state["orders"]],
        balance=state["balance"],
    ))


@router.post("/paper/orders", response_model=ApiResponse[PaperOrderOut], status_code=201)
async def create_paper_order(body: PaperOrderRequest):
    broker = get_paper_broker()
    order = broker.execute_order(
        symbol=body.symbol,
        side=body.side,
        order_type=body.order_type,
        quantity=body.quantity,
        price=body.price,
        strategy_id=body.strategy_id,
    )
    return ApiResponse(data=PaperOrderOut.model_validate(order))


@router.post("/paper/reset", response_model=ApiResponse[dict])
async def reset_paper():
    from app.core.config import get_settings
    from app.paper import PaperBroker
    import app.paper as paper_module

    settings = get_settings()
    paper_module._paper_broker = PaperBroker(
        initial_balance=settings.paper_initial_balance,
        fee_rate=settings.paper_fee_rate,
    )
    return ApiResponse(data={"message": "Paper trading reset", "balance": settings.paper_initial_balance})
