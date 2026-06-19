"""API router aggregation."""
from __future__ import annotations

from fastapi import APIRouter

from .dashboard import router as dashboard_router
from .exchanges import router as exchanges_router
from .accounts import router as accounts_router
from .market import router as market_router
from .strategies import router as strategies_router
from .strategy_versions import router as strategy_versions_router
from .orders import router as orders_router
from .positions import router as positions_router
from .risk import router as risk_router
from .backtest import router as backtest_router
from .paper import router as paper_router
from .logs import router as logs_router
from .instruments import router as instruments_router
from .monitoring import router as monitoring_router
from .guard import router as guard_router
from .ws_market import router as ws_market_router
from .alerting import router as alerting_router
from .performance import router as performance_router
from .strategy_editor import router as strategy_editor_router
from .strategy_market import router as strategy_market_router
from .notifications_api import router as notifications_router
from .copy_trade import router as copy_trade_router
from .arbitrage import router as arbitrage_router
from .open_api import router as open_api_router
from .ai_assistant import router as ai_assistant_router
from .docs_center import router as docs_center_router
from .user_experience import router as ux_router

api_router = APIRouter(prefix="/api")

api_router.include_router(dashboard_router, tags=["dashboard"])
api_router.include_router(exchanges_router, tags=["exchanges"])
api_router.include_router(accounts_router, tags=["accounts"])
api_router.include_router(market_router, tags=["market"])
api_router.include_router(strategies_router, tags=["strategies"])
api_router.include_router(strategy_versions_router, tags=["strategy-versions"])
api_router.include_router(orders_router, tags=["orders"])
api_router.include_router(positions_router, tags=["positions"])
api_router.include_router(risk_router, tags=["risk"])
api_router.include_router(backtest_router, tags=["backtest"])
api_router.include_router(paper_router, tags=["paper"])
api_router.include_router(logs_router, tags=["logs"])
api_router.include_router(instruments_router, tags=["instruments"])
api_router.include_router(monitoring_router, tags=["monitoring"])
api_router.include_router(guard_router, tags=["guard"])
api_router.include_router(ws_market_router, tags=["market-websocket"])
api_router.include_router(alerting_router, tags=["alerting"])
api_router.include_router(performance_router, tags=["performance"])
api_router.include_router(strategy_editor_router, tags=["strategy-editor"])
api_router.include_router(strategy_market_router, tags=["strategy-market"])
api_router.include_router(notifications_router, tags=["notifications"])
api_router.include_router(copy_trade_router, tags=["copy-trade"])
api_router.include_router(arbitrage_router, tags=["arbitrage"])
api_router.include_router(open_api_router, tags=["open-api"])
api_router.include_router(ai_assistant_router, tags=["ai-assistant"])
api_router.include_router(docs_center_router, tags=["docs"])
api_router.include_router(ux_router, tags=["user-experience"])
