"""AI智能策略助手服务 — LLM集成、自然语言生成策略、智能优化、对话助手."""
from __future__ import annotations

import json
import logging
from typing import AsyncIterator

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_STRATEGY = """你是玄鲸量化交易系统的AI策略助手，专精于加密货币量化交易策略开发。

你的职责：
1. 根据用户自然语言描述，生成完整的Python策略代码（基于BaseStrategy SDK）
2. 分析现有策略的弱点并提出优化建议
3. 提供行情分析和交易建议
4. 回答量化交易相关问题

策略代码规范：
- 必须继承 BaseStrategy 类
- 实现 on_bar(self, bar: BarData) 方法处理K线数据
- 使用 self.emit_signal(side, price, quantity, stop_loss, take_profit) 发出信号
- 使用 self.get_position(symbol) 查询持仓
- 使用 self.log(message) 记录日志
- 可用指标：self.sma/ema/rsi/macd/boll/atr/vwap 等方法
- 参数通过 __init__ 的 params 字典传入

生成策略代码时：
1. 先简要说明策略思路
2. 给出完整可运行的代码
3. 解释关键参数含义
4. 给出推荐回测参数范围
5. 提示风险注意事项"""

SYSTEM_PROMPT_OPTIMIZE = """你是玄鲸量化交易系统的AI策略优化助手。

你将收到一个策略的代码和回测/实盘绩效数据，请分析：
1. 策略弱点（最大回撤、胜率偏低、盈亏比不合理等）
2. 参数优化建议（具体参数值建议）
3. 止盈止损优化
4. 仓位管理优化
5. 可能的风险点

给出具体、可操作的优化建议，附带代码修改示例。"""

SYSTEM_PROMPT_ANALYSIS = """你是玄鲸量化交易系统的AI行情分析师。

你可以分析：
1. 大盘走势（BTC主导趋势、市场周期判断）
2. 交易机会提示（支撑阻力、形态识别、异常量价）
3. 风险预警（波动率突变、资金费率异常、链上大额转账）
4. 市场情绪（恐惧贪婪指数、多空比、资金流向）

分析基于客观数据，不做价格预测，只提供风险收益分析。"""

SYSTEM_PROMPT_CHAT = """你是玄鲸量化交易系统的AI助手，可以帮助用户：
1. 查询账户、策略、订单、持仓信息（你需要告诉用户去哪个页面查看）
2. 解释系统功能和操作方法
3. 提供量化交易入门指导
4. 回答技术指标相关问题
5. 协助理解风控规则

回答要简洁专业，涉及实盘操作时务必提醒风险。"""


def _get_text_content(content) -> str:
    """安全提取文本内容."""
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        if content and isinstance(content[0], str):
            return " ".join(content)
        return " ".join(
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        )
    return str(content)


class AIAssistantService:
    """AI智能策略助手."""

    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is None:
            from coze_coding_dev_sdk import LLMClient
            self._client = LLMClient()
        return self._client

    def _build_context(self, context_data: dict | None = None) -> str:
        """构建系统上下文信息."""
        parts = ["当前系统信息："]
        if context_data:
            if context_data.get("account"):
                parts.append(f"- 账户余额: {context_data['account']}")
            if context_data.get("positions"):
                parts.append(f"- 持仓信息: {context_data['positions']}")
            if context_data.get("strategies"):
                parts.append(f"- 运行策略: {context_data['strategies']}")
        return "\n".join(parts)

    async def generate_strategy(self, description: str) -> str:
        """自然语言生成策略代码."""
        client = self._get_client()
        messages = [
            SystemMessage(content=SYSTEM_PROMPT_STRATEGY),
            HumanMessage(content=f"请根据以下交易思路生成Python策略代码：\n\n{description}"),
        ]
        response = client.invoke(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.3,
            max_completion_tokens=8192,
        )
        return _get_text_content(response.content)

    async def generate_strategy_stream(self, description: str) -> AsyncIterator[str]:
        """流式生成策略代码."""
        client = self._get_client()
        messages = [
            SystemMessage(content=SYSTEM_PROMPT_STRATEGY),
            HumanMessage(content=f"请根据以下交易思路生成Python策略代码：\n\n{description}"),
        ]
        for chunk in client.stream(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.3,
            max_completion_tokens=8192,
        ):
            if chunk.content:
                text = _get_text_content(chunk.content) if not isinstance(chunk.content, str) else chunk.content
                if text:
                    yield text

    async def optimize_strategy(
        self, code: str, performance_data: dict | None = None
    ) -> str:
        """策略智能优化."""
        client = self._get_client()
        perf_str = ""
        if performance_data:
            perf_str = f"\n\n策略绩效数据：\n{json.dumps(performance_data, indent=2, ensure_ascii=False)}"
        messages = [
            SystemMessage(content=SYSTEM_PROMPT_OPTIMIZE),
            HumanMessage(
                content=f"请分析以下策略代码并提供优化建议：\n\n```python\n{code}\n```{perf_str}"
            ),
        ]
        response = client.invoke(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.5,
            max_completion_tokens=8192,
        )
        return _get_text_content(response.content)

    async def optimize_strategy_stream(
        self, code: str, performance_data: dict | None = None
    ) -> AsyncIterator[str]:
        """流式策略优化."""
        client = self._get_client()
        perf_str = ""
        if performance_data:
            perf_str = f"\n\n策略绩效数据：\n{json.dumps(performance_data, indent=2, ensure_ascii=False)}"
        messages = [
            SystemMessage(content=SYSTEM_PROMPT_OPTIMIZE),
            HumanMessage(
                content=f"请分析以下策略代码并提供优化建议：\n\n```python\n{code}\n```{perf_str}"
            ),
        ]
        for chunk in client.stream(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.5,
            max_completion_tokens=8192,
        ):
            if chunk.content:
                text = _get_text_content(chunk.content) if not isinstance(chunk.content, str) else chunk.content
                if text:
                    yield text

    async def analyze_market(self, market_data: dict | None = None) -> str:
        """行情智能分析."""
        client = self._get_client()
        data_str = ""
        if market_data:
            data_str = f"\n\n市场数据：\n{json.dumps(market_data, indent=2, ensure_ascii=False)}"
        messages = [
            SystemMessage(content=SYSTEM_PROMPT_ANALYSIS),
            HumanMessage(content=f"请提供当前加密货币市场分析。{data_str}"),
        ]
        response = client.invoke(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.5,
            max_completion_tokens=4096,
        )
        return _get_text_content(response.content)

    async def chat(
        self,
        message: str,
        history: list[dict] | None = None,
        context_data: dict | None = None,
    ) -> str:
        """AI对话助手."""
        client = self._get_client()
        context = self._build_context(context_data)
        messages = [SystemMessage(content=f"{SYSTEM_PROMPT_CHAT}\n\n{context}")]
        if history:
            for h in history[-10:]:
                if h.get("role") == "user":
                    messages.append(HumanMessage(content=h["content"]))
                elif h.get("role") == "assistant":
                    messages.append(AIMessage(content=h["content"]))
        messages.append(HumanMessage(content=message))
        response = client.invoke(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.7,
            max_completion_tokens=4096,
        )
        return _get_text_content(response.content)

    async def chat_stream(
        self,
        message: str,
        history: list[dict] | None = None,
        context_data: dict | None = None,
    ) -> AsyncIterator[str]:
        """流式AI对话."""
        client = self._get_client()
        context = self._build_context(context_data)
        messages = [SystemMessage(content=f"{SYSTEM_PROMPT_CHAT}\n\n{context}")]
        if history:
            for h in history[-10:]:
                if h.get("role") == "user":
                    messages.append(HumanMessage(content=h["content"]))
                elif h.get("role") == "assistant":
                    messages.append(AIMessage(content=h["content"]))
        messages.append(HumanMessage(content=message))
        for chunk in client.stream(
            messages=messages,
            model="doubao-seed-2-0-lite-260215",
            temperature=0.7,
            max_completion_tokens=4096,
        ):
            if chunk.content:
                text = _get_text_content(chunk.content) if not isinstance(chunk.content, str) else chunk.content
                if text:
                    yield text


ai_service = AIAssistantService()
