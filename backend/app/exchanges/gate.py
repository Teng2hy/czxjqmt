"""Gate.io exchange adapter via ccxt.

Supports:
- Spot trading
- USDT perpetual futures (swap)
"""
from __future__ import annotations

import ccxt.async_support as ccxt_async

from app.exchanges import ExchangeAdapter, register_adapter


@register_adapter("gate")
class GateAdapter(ExchangeAdapter):
    """Gate.io adapter — wraps ccxt gate implementation."""

    def _create_exchange(self) -> ccxt_async.Exchange:
        config: dict = {
            "apiKey": self.api_key or "",
            "secret": self.api_secret or "",
            "enableRateLimit": True,
            "options": {
                "defaultType": "spot",
            },
        }
        if self.testnet:
            # Gate.io testnet support via sandbox mode
            config["sandbox"] = True
        return ccxt_async.gate(config)
