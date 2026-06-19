"""
统一错误码与业务异常

为所有 API 提供一致的错误码、错误消息和 HTTP 状态码映射
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from fastapi import HTTPException


class ErrorCode(str, Enum):
    """统一错误码枚举"""

    # ── 通用错误 (1xxx) ──
    UNKNOWN = "ERR_1000"
    INVALID_PARAMS = "ERR_1001"
    NOT_FOUND = "ERR_1002"
    ALREADY_EXISTS = "ERR_1003"
    OPERATION_FAILED = "ERR_1004"
    RATE_LIMITED = "ERR_1005"
    SERVICE_UNAVAILABLE = "ERR_1006"

    # ── 认证与权限 (2xxx) ──
    UNAUTHORIZED = "ERR_2001"
    FORBIDDEN = "ERR_2002"
    INVALID_API_KEY = "ERR_2003"
    API_KEY_EXPIRED = "ERR_2004"
    IP_NOT_ALLOWED = "ERR_2005"

    # ── 账户与交易所 (3xxx) ──
    ACCOUNT_NOT_FOUND = "ERR_3001"
    ACCOUNT_INACTIVE = "ERR_3002"
    EXCHANGE_NOT_SUPPORTED = "ERR_3003"
    EXCHANGE_API_ERROR = "ERR_3004"
    EXCHANGE_CONNECTION_FAILED = "ERR_3005"
    API_KEY_VALIDATION_FAILED = "ERR_3006"

    # ── 订单与交易 (4xxx) ──
    ORDER_REJECTED = "ERR_4001"
    ORDER_NOT_FOUND = "ERR_4002"
    ORDER_ALREADY_CANCELLED = "ERR_4003"
    INSUFFICIENT_BALANCE = "ERR_4004"
    INVALID_ORDER_SIZE = "ERR_4005"
    PRICE_OUT_OF_RANGE = "ERR_4006"
    TRADING_PAUSED = "ERR_4007"

    # ── 风控 (5xxx) ──
    RISK_CHECK_FAILED = "ERR_5001"
    RISK_RULE_VIOLATION = "ERR_5002"
    CIRCUIT_BREAKER_TRIGGERED = "ERR_5003"
    DAILY_LOSS_LIMIT = "ERR_5004"
    MAX_DRAWDOWN_EXCEEDED = "ERR_5005"
    CONSECUTIVE_LOSS_LIMIT = "ERR_5006"

    # ── 实盘防护 (6xxx) ──
    LIVE_TRADING_DISABLED = "ERR_6001"
    LIVE_CHECKLIST_NOT_PASSED = "ERR_6002"
    LIVE_GUARD_BLOCKED = "ERR_6003"
    EMERGENCY_STOP_ACTIVE = "ERR_6004"

    # ── 策略 (7xxx) ──
    STRATEGY_NOT_FOUND = "ERR_7001"
    STRATEGY_ALREADY_RUNNING = "ERR_7002"
    STRATEGY_CODE_INVALID = "ERR_7003"
    STRATEGY_EXECUTION_ERROR = "ERR_7004"

    # ── 数据与行情 (8xxx) ──
    KLINES_NOT_AVAILABLE = "ERR_8001"
    TICKER_UNAVAILABLE = "ERR_8002"
    DATA_SYNC_FAILED = "ERR_8003"


# 错误码 → 默认消息映射
_ERROR_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.UNKNOWN: "未知错误",
    ErrorCode.INVALID_PARAMS: "参数校验失败",
    ErrorCode.NOT_FOUND: "资源不存在",
    ErrorCode.ALREADY_EXISTS: "资源已存在",
    ErrorCode.OPERATION_FAILED: "操作失败",
    ErrorCode.RATE_LIMITED: "请求频率超限",
    ErrorCode.SERVICE_UNAVAILABLE: "服务暂不可用",
    ErrorCode.UNAUTHORIZED: "未授权",
    ErrorCode.FORBIDDEN: "禁止访问",
    ErrorCode.INVALID_API_KEY: "API Key 无效",
    ErrorCode.API_KEY_EXPIRED: "API Key 已过期",
    ErrorCode.IP_NOT_ALLOWED: "IP 不在白名单中",
    ErrorCode.ACCOUNT_NOT_FOUND: "账户不存在",
    ErrorCode.ACCOUNT_INACTIVE: "账户已停用",
    ErrorCode.EXCHANGE_NOT_SUPPORTED: "交易所不受支持",
    ErrorCode.EXCHANGE_API_ERROR: "交易所 API 错误",
    ErrorCode.EXCHANGE_CONNECTION_FAILED: "交易所连接失败",
    ErrorCode.API_KEY_VALIDATION_FAILED: "API Key 验证失败",
    ErrorCode.ORDER_REJECTED: "订单被拒绝",
    ErrorCode.ORDER_NOT_FOUND: "订单不存在",
    ErrorCode.ORDER_ALREADY_CANCELLED: "订单已取消",
    ErrorCode.INSUFFICIENT_BALANCE: "余额不足",
    ErrorCode.INVALID_ORDER_SIZE: "订单数量无效",
    ErrorCode.PRICE_OUT_OF_RANGE: "价格超出范围",
    ErrorCode.TRADING_PAUSED: "交易已暂停",
    ErrorCode.RISK_CHECK_FAILED: "风控检查失败",
    ErrorCode.RISK_RULE_VIOLATION: "违反风控规则",
    ErrorCode.CIRCUIT_BREAKER_TRIGGERED: "熔断器已触发",
    ErrorCode.DAILY_LOSS_LIMIT: "日亏损超限",
    ErrorCode.MAX_DRAWDOWN_EXCEEDED: "最大回撤超限",
    ErrorCode.CONSECUTIVE_LOSS_LIMIT: "连续亏损超限",
    ErrorCode.LIVE_TRADING_DISABLED: "实盘交易未开启",
    ErrorCode.LIVE_CHECKLIST_NOT_PASSED: "实盘启动条件未满足",
    ErrorCode.LIVE_GUARD_BLOCKED: "实盘防护拦截",
    ErrorCode.EMERGENCY_STOP_ACTIVE: "紧急停止已激活",
    ErrorCode.STRATEGY_NOT_FOUND: "策略不存在",
    ErrorCode.STRATEGY_ALREADY_RUNNING: "策略已在运行",
    ErrorCode.STRATEGY_CODE_INVALID: "策略代码无效",
    ErrorCode.STRATEGY_EXECUTION_ERROR: "策略执行错误",
    ErrorCode.KLINES_NOT_AVAILABLE: "K线数据不可用",
    ErrorCode.TICKER_UNAVAILABLE: "行情数据不可用",
    ErrorCode.DATA_SYNC_FAILED: "数据同步失败",
}

# 错误码 → HTTP 状态码映射
_ERROR_STATUS: dict[ErrorCode, int] = {
    ErrorCode.UNKNOWN: 500,
    ErrorCode.INVALID_PARAMS: 422,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.ALREADY_EXISTS: 409,
    ErrorCode.OPERATION_FAILED: 500,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.SERVICE_UNAVAILABLE: 503,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.INVALID_API_KEY: 401,
    ErrorCode.API_KEY_EXPIRED: 401,
    ErrorCode.IP_NOT_ALLOWED: 403,
    ErrorCode.ACCOUNT_NOT_FOUND: 404,
    ErrorCode.ACCOUNT_INACTIVE: 400,
    ErrorCode.EXCHANGE_NOT_SUPPORTED: 400,
    ErrorCode.EXCHANGE_API_ERROR: 502,
    ErrorCode.EXCHANGE_CONNECTION_FAILED: 502,
    ErrorCode.API_KEY_VALIDATION_FAILED: 400,
    ErrorCode.ORDER_REJECTED: 400,
    ErrorCode.ORDER_NOT_FOUND: 404,
    ErrorCode.ORDER_ALREADY_CANCELLED: 400,
    ErrorCode.INSUFFICIENT_BALANCE: 400,
    ErrorCode.INVALID_ORDER_SIZE: 400,
    ErrorCode.PRICE_OUT_OF_RANGE: 400,
    ErrorCode.TRADING_PAUSED: 409,
    ErrorCode.RISK_CHECK_FAILED: 400,
    ErrorCode.RISK_RULE_VIOLATION: 400,
    ErrorCode.CIRCUIT_BREAKER_TRIGGERED: 409,
    ErrorCode.DAILY_LOSS_LIMIT: 400,
    ErrorCode.MAX_DRAWDOWN_EXCEEDED: 400,
    ErrorCode.CONSECUTIVE_LOSS_LIMIT: 400,
    ErrorCode.LIVE_TRADING_DISABLED: 403,
    ErrorCode.LIVE_CHECKLIST_NOT_PASSED: 403,
    ErrorCode.LIVE_GUARD_BLOCKED: 403,
    ErrorCode.EMERGENCY_STOP_ACTIVE: 409,
    ErrorCode.STRATEGY_NOT_FOUND: 404,
    ErrorCode.STRATEGY_ALREADY_RUNNING: 409,
    ErrorCode.STRATEGY_CODE_INVALID: 400,
    ErrorCode.STRATEGY_EXECUTION_ERROR: 500,
    ErrorCode.KLINES_NOT_AVAILABLE: 404,
    ErrorCode.TICKER_UNAVAILABLE: 503,
    ErrorCode.DATA_SYNC_FAILED: 500,
}


class BusinessException(Exception):
    """
    业务异常类

    抛出此异常后，由 ErrorHandlerMiddleware 统一处理为 JSON 响应
    """

    def __init__(
        self,
        code: ErrorCode,
        message: str | None = None,
        detail: Any = None,
    ):
        self.code = code
        self.message = message or _ERROR_MESSAGES.get(code, "未知错误")
        self.detail = detail
        self.http_status = _ERROR_STATUS.get(code, 500)
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """转换为 API 响应格式"""
        result: dict[str, Any] = {
            "success": False,
            "error": self.message,
            "error_code": self.code.value,
        }
        if self.detail is not None:
            result["detail"] = self.detail
        return result

    def to_http_exception(self) -> HTTPException:
        """转换为 FastAPI HTTPException"""
        return HTTPException(
            status_code=self.http_status,
            detail=self.to_dict(),
        )
