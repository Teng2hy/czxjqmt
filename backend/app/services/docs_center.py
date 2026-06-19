"""文档中心服务 — 用户手册/开发者文档/FAQ."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# 文档数据
DOCS_CATEGORIES: list[dict[str, Any]] = [
    {
        "id": "quickstart",
        "name": "快速上手",
        "icon": "RocketOutlined",
        "order": 1,
        "articles": [
            {
                "id": "qs-overview",
                "title": "系统概览",
                "category": "quickstart",
                "tags": ["入门", "概览"],
                "content": """# 系统概览

## 玄鲸量化交易系统

玄鲸量化交易系统是一个专业级多交易所加密货币自动量化交易平台。

### 核心特性

- **多交易所支持**：Gate.io、Binance、OKX、Bybit 等主流交易所
- **策略引擎**：9种内置策略模板 + 自定义策略SDK
- **5层风控**：账户级 → 交易所级 → 策略级 → 交易对级 → 订单级
- **4级熔断**：告警 → 暂停开仓 → 全暂停 → 紧急平仓
- **实盘防护**：LiveGuard 小资金实盘保护
- **AI助手**：自然语言生成策略、智能优化、行情分析

### 系统架构

```
前端 (React + Next.js)
  ↓ API代理
后端 (FastAPI + SQLAlchemy)
  ↓ 适配器
交易所 (ccxt)
```

### 安全原则

1. API Key 加密存储（AES-256-GCM）
2. 实盘默认关闭，需二次确认
3. 所有订单经过风控检查
4. 完整审计日志
""",
            },
            {
                "id": "qs-first-run",
                "title": "首次使用指南",
                "category": "quickstart",
                "tags": ["入门", "配置"],
                "content": """# 首次使用指南

## 1. 创建交易所账户

1. 进入「设置」页面
2. 点击「添加账户」
3. 选择交易所（如 Gate.io）
4. 输入 API Key 和 Secret Key
5. 选择模式：TestNet（推荐先试用）

## 2. 体验模拟盘

1. 进入「实盘交易」页面
2. 确认当前为模拟盘模式
3. 在下单面板选择交易对
4. 输入数量，点击买入/卖出

## 3. 运行策略

1. 进入「策略市场」选择策略
2. 点击「订阅」添加策略
3. 配置参数（交易对、金额等）
4. 点击「启动」开始运行

## 4. 查看绩效

1. 进入「绩效分析」页面
2. 查看收益率、回撤、夏普比率等
3. 切换不同时间范围分析

## 5. 开启实盘（谨慎！）

1. 确保已通过模拟盘验证
2. 完成10项启动条件检查
3. 设置实盘密码
4. 二次确认开启
""",
            },
            {
                "id": "qs-safety",
                "title": "安全注意事项",
                "category": "quickstart",
                "tags": ["安全", "风控"],
                "content": """# 安全注意事项

## API Key 安全

- API Key 使用 AES-256-GCM 加密存储
- 只显示掩码（前4后4位）
- 建议设置 IP 白名单
- 禁止授予提现权限

## 实盘安全

- 实盘默认关闭
- 开启需要二次确认（密码）
- LiveGuard 小资金保护
  - 单笔最大风险 0.5%
  - 日最大亏损 2%
  - 最大杠杆 2x
  - 禁止马丁加仓

## 风控系统

- 5层风控自动检查所有订单
- 4级熔断自动保护
- 连续亏损自动暂停
- 回撤超限自动止损

## 紧急操作

- 一键平仓：立即平掉所有持仓
- 一键暂停：暂停所有新开仓
- 紧急停止：平仓 + 暂停 + 关闭实盘
""",
            },
        ],
    },
    {
        "id": "strategy",
        "name": "策略使用",
        "icon": "ExperimentOutlined",
        "order": 2,
        "articles": [
            {
                "id": "st-templates",
                "title": "内置策略模板",
                "category": "strategy",
                "tags": ["策略", "模板"],
                "content": """# 内置策略模板

## 网格策略 (Grid)

在价格区间内设置多个买卖网格，低买高卖赚取差价。

**适用场景**：震荡行情
**参数**：
- grid_count: 网格数量
- price_range: 价格区间
- amount_per_grid: 每格交易量

## 均线交叉 (MA Cross)

短期均线上穿长期均线做多，下穿做空。

**适用场景**：趋势行情
**参数**：
- fast_period: 快线周期（默认10）
- slow_period: 慢线周期（默认30）

## 布林带策略 (Bollinger)

价格触及布林带下轨做多，触及上轨做空。

**适用场景**：均值回归行情
**参数**：
- period: 周期（默认20）
- std_dev: 标准差倍数（默认2）

## RSI策略

RSI低于超卖线做多，高于超买线做空。

**适用场景**：震荡行情
**参数**：
- period: 周期（默认14）
- oversold: 超卖线（默认30）
- overbought: 超买线（默认70）

## 趋势回踩VWAP ATR

综合EMA+VWAP+ATR+RSI的趋势回踩策略，盈亏比≥1.5才入场。

**适用场景**：趋势行情
**参数**：
- ema_fast/mid/slow: EMA周期
- atr_period: ATR周期
- risk_reward: 盈亏比阈值

## 马丁格尔策略

网格加仓策略，亏损时加倍投入，盈利时全部平仓。

**⚠️ 高风险策略，需配合严格风控**

## 定投策略

定期定额投资，支持智能估值定投。

## 套利策略

期现套利和跨交易所价差套利。
""",
            },
            {
                "id": "st-custom",
                "title": "自定义策略开发",
                "category": "strategy",
                "tags": ["策略", "开发", "SDK"],
                "content": """# 自定义策略开发

## BaseStrategy SDK

所有自定义策略必须继承 `BaseStrategy` 类：

```python
from strategies.custom_sdk import BaseStrategy

class MyStrategy(BaseStrategy):
    def __init__(self, params: dict):
        super().__init__(params)
        self.fast_period = params.get('fast_period', 10)
        self.slow_period = params.get('slow_period', 30)

    def on_bar(self, bar):
        # 获取指标
        fast_ma = self.ema(bar.symbol, self.fast_period)
        slow_ma = self.ema(bar.symbol, self.slow_period)

        # 发出信号
        if fast_ma > slow_ma:
            self.emit_signal(
                side='buy',
                price=bar.close,
                quantity=1,
                stop_loss=bar.close * 0.98,
                take_profit=bar.close * 1.04
            )
        elif fast_ma < slow_ma:
            self.emit_signal(
                side='sell',
                price=bar.close,
                quantity=1,
                stop_loss=bar.close * 1.02,
                take_profit=bar.close * 0.96
            )
```

## 可用指标

| 方法 | 说明 | 参数 |
|------|------|------|
| `self.sma(symbol, period)` | 简单移动平均 | symbol, period |
| `self.ema(symbol, period)` | 指数移动平均 | symbol, period |
| `self.rsi(symbol, period)` | RSI指标 | symbol, period |
| `self.macd(symbol)` | MACD指标 | symbol |
| `self.boll(symbol, period, std)` | 布林带 | symbol, period, std |
| `self.atr(symbol, period)` | ATR指标 | symbol, period |
| `self.vwap(symbol)` | VWAP | symbol |

## 发出信号

```python
self.emit_signal(
    side='buy',          # 'buy' 或 'sell'
    price=50000,         # 目标价格
    quantity=0.01,       # 数量
    stop_loss=49000,     # 止损价
    take_profit=52000    # 止盈价
)
```

## 其他API

- `self.get_position(symbol)` — 获取持仓
- `self.log(message)` — 记录日志
- `self.params` — 策略参数字典
""",
            },
            {
                "id": "st-ai",
                "title": "AI策略助手",
                "category": "strategy",
                "tags": ["策略", "AI", "助手"],
                "content": """# AI策略助手

## 自然语言生成策略

1. 进入「AI助手」页面
2. 用自然语言描述交易思路，例如：
   - "当RSI低于30且价格在布林带下轨附近时买入，RSI高于70且价格在上轨附近时卖出"
   - "基于VWAP的日内均值回归策略"
3. AI自动生成完整的Python策略代码
4. 可直接复制到策略编辑器中使用

## 策略智能优化

1. 在策略编辑器中打开已有策略
2. 点击「AI优化」按钮
3. AI分析策略弱点并给出优化建议
4. 包括参数调整、止损止盈优化、仓位管理建议

## 行情智能分析

1. 在AI助手中询问市场行情
2. AI提供大盘走势分析、交易机会提示
3. 不做价格预测，只提供风险收益分析

## 注意事项

- AI生成的策略需要经过回测验证
- AI建议仅供参考，不构成投资建议
- 实盘使用前必须在模拟盘充分验证
""",
            },
        ],
    },
    {
        "id": "backtest",
        "name": "回测操作",
        "icon": "LineChartOutlined",
        "order": 3,
        "articles": [
            {
                "id": "bt-guide",
                "title": "回测操作指南",
                "category": "backtest",
                "tags": ["回测", "教程"],
                "content": """# 回测操作指南

## 基本回测

1. 进入「策略管理」页面
2. 选择要回测的策略
3. 设置回测参数：
   - 交易对（如 BTC/USDT）
   - 时间范围
   - 初始资金
   - 策略参数
4. 点击「运行回测」
5. 查看回测结果：
   - 收益率曲线
   - 最大回撤
   - 夏普比率
   - 交易明细

## 回测对比

1. 运行多个回测（不同参数/策略）
2. 在回测结果页点击「对比」
3. 选择要对比的回测结果
4. 查看叠加曲线和对比表格

## Walk Forward分析

1. 设置滚动窗口参数
2. 运行Walk Forward分析
3. 查看样本内/样本外对比
4. 检测过拟合风险

## 注意事项

- 历史表现不代表未来收益
- 注意滑点和手续费设置
- 避免过度拟合参数
- 建议使用Walk Forward验证策略稳健性
""",
            },
        ],
    },
    {
        "id": "live",
        "name": "实盘交易",
        "icon": "ThunderboltOutlined",
        "order": 4,
        "articles": [
            {
                "id": "lv-guide",
                "title": "实盘交易注意事项",
                "category": "live",
                "tags": ["实盘", "安全"],
                "content": """# 实盘交易注意事项

## 开启实盘的条件

1. 环境变量 ENABLE_LIVE_TRADING=true
2. 完成二次确认（输入密码）
3. API Key 无提现权限
4. 风控配置完整
5. 策略已发布
6. 回测通过
7. 模拟盘运行24小时
8. TestNet通过
9. 持仓已同步
10. 无异常告警

## 实盘模式标识

开启实盘后：
- 页面顶部显示红色警示条
- 实盘模式红色边框
- 紧急停止按钮醒目显示

## 风控保护

- 所有订单必须通过5层风控检查
- LiveGuard 小资金保护（$10,000以内）
- 4级熔断自动保护

## 紧急操作

| 操作 | 效果 |
|------|------|
| 一键平仓 | 平掉所有持仓 |
| 一键暂停 | 暂停新开仓 |
| 紧急停止 | 平仓 + 暂停 + 关闭实盘 |

## 实盘建议

- 从小资金开始
- 严格设置止损
- 定期检查持仓
- 关注风控告警
- 保持策略一致性
""",
            },
        ],
    },
    {
        "id": "faq",
        "name": "常见问题",
        "icon": "QuestionCircleOutlined",
        "order": 5,
        "articles": [
            {
                "id": "faq-general",
                "title": "常见问题 FAQ",
                "category": "faq",
                "tags": ["FAQ"],
                "content": """# 常见问题

## Q: API Key安全吗？
A: API Key使用AES-256-GCM加密存储，页面只显示掩码。建议设置IP白名单，不要授予提现权限。

## Q: 实盘和模拟盘数据隔离吗？
A: 是的，TestNet和实盘使用不同的交易所API，数据完全隔离。

## Q: 策略亏钱了怎么办？
A: 风控系统会自动监控，连续亏损会暂停策略。你也可以手动设置止损线。

## Q: 如何紧急停止交易？
A: 页面顶部有「紧急停止」按钮，会一键平仓+暂停交易+关闭实盘。

## Q: 自定义策略安全吗？
A: 策略在沙箱中执行，有超时限制和危险操作检测。所有订单仍需经过风控。

## Q: 支持哪些交易所？
A: 目前支持 Gate.io、Binance、OKX、Bybit。可通过适配器扩展更多交易所。

## Q: 手续费如何计算？
A: 回测中默认使用0.1%手续费，实盘按交易所实际费率计算。

## Q: 如何备份数据？
A: 系统使用PostgreSQL数据库，建议定期备份。审计日志记录所有操作。

## Q: AI生成的策略可靠吗？
A: AI生成的策略仅供参考，必须经过充分回测和模拟盘验证才能实盘使用。

## Q: 系统是否开源？
A: 玄鲸量化交易系统为专业级量化平台，具体授权方式请联系管理员。
""",
            },
        ],
    },
    {
        "id": "developer",
        "name": "开发者文档",
        "icon": "CodeOutlined",
        "order": 6,
        "articles": [
            {
                "id": "dev-architecture",
                "title": "架构设计",
                "category": "developer",
                "tags": ["架构", "开发"],
                "content": """# 架构设计

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React 19 + TypeScript + Ant Design 5 + Next.js 16 |
| 后端 | Python FastAPI + SQLAlchemy 2.0 + asyncpg |
| 数据库 | PostgreSQL (Supabase) |
| 缓存 | 内存缓存 (TTL) |
| 任务队列 | Celery + APScheduler |
| 部署 | Docker Compose |

## 核心设计原则

1. **策略层不关心交易所差异** — ExchangeAdapter 统一接口
2. **所有交易必须经过风控** — evaluate_risk() 强制校验
3. **实盘默认关闭** — LiveGuard 显式开启
4. **API Key 加密存储** — AES-256-GCM
5. **订单全生命周期审计** — AuditLog

## 订单执行流程

```
策略信号 → OrderIntent → LiveGuard → 风控(5层) → 精度修正 → 交易所下单 → 状态同步 → 持仓更新
```

## 数据库表

共17张核心表：exchanges, accounts, api_keys, klines, strategies, strategy_versions, order_intents, orders, positions, risk_rules, risk_events, backtest_results, audit_logs, instrument_rules, signal_sources, signal_followers, signal_logs, open_api_keys

## API端点

90+ 个API端点，覆盖交易、策略、风控、监控、通知等全部功能。
""",
            },
            {
                "id": "dev-api",
                "title": "API开发文档",
                "category": "developer",
                "tags": ["API", "开发"],
                "content": """# API开发文档

## API规范

- RESTful 风格
- 统一响应格式：`{ data: ..., error: ... }`
- 错误中间件统一处理异常
- 请求日志中间件记录所有请求
- Gzip压缩响应
- 限流：60次/分钟（默认）

## 认证

API开放平台密钥管理：
- 创建API Key（设置权限：只读/交易）
- IP白名单
- SHA-256哈希验证

## 核心端点

| 模块 | 路径前缀 | 功能 |
|------|----------|------|
| Dashboard | /api/dashboard | 控制台统计 |
| Exchanges | /api/exchanges | 交易所管理 |
| Accounts | /api/accounts | 账户管理 |
| Strategies | /api/strategies | 策略管理 |
| Orders | /api/orders | 订单管理 |
| Positions | /api/positions | 持仓管理 |
| Risk | /api/risk | 风控管理 |
| Market | /api/market | 行情数据 |
| Backtest | /api/backtest | 回测 |
| AI | /api/ai | AI助手 |
| Monitoring | /api/monitoring | 监控 |
""",
            },
            {
                "id": "dev-exchange",
                "title": "交易所适配器开发",
                "category": "developer",
                "tags": ["交易所", "适配器", "开发"],
                "content": """# 交易所适配器开发

## ExchangeAdapter 基类

所有适配器必须继承 ExchangeAdapter 并使用 `@register_adapter("slug")` 注册：

```python
from app.exchanges import ExchangeAdapter, register_adapter

@register_adapter("my_exchange")
class MyExchangeAdapter(ExchangeAdapter):
    async def fetch_ticker(self, symbol: str) -> dict:
        ...

    async def fetch_klines(self, symbol: str, timeframe: str, limit: int = 100) -> list:
        ...

    async def create_order(self, symbol: str, side: str, amount: float, price: float = None, ...) -> dict:
        ...

    async def cancel_order(self, order_id: str, symbol: str) -> dict:
        ...

    async def fetch_balance(self) -> dict:
        ...

    async def fetch_positions(self) -> list:
        ...
```

## 交易对映射

实现 `normalize_symbol()` 和 `denormalize_symbol()` 方法：
- 内部格式：BTC/USDT
- 交易所格式：BTCUSDT / btc-usdt / etc.

## 精度规则

从 `instrument_rules` 表读取或通过 `fetch_markets()` 同步。
""",
            },
        ],
    },
]


def get_all_categories() -> list[dict[str, Any]]:
    """获取所有文档分类."""
    return [
        {
            "id": c["id"],
            "name": c["name"],
            "icon": c["icon"],
            "order": c["order"],
            "article_count": len(c["articles"]),
        }
        for c in DOCS_CATEGORIES
    ]


def get_articles_by_category(category_id: str) -> list[dict[str, Any]]:
    """获取分类下的文章列表."""
    for c in DOCS_CATEGORIES:
        if c["id"] == category_id:
            return [
                {
                    "id": a["id"],
                    "title": a["title"],
                    "category": a["category"],
                    "tags": a["tags"],
                }
                for a in c["articles"]
            ]
    return []


def get_article(article_id: str) -> dict[str, Any] | None:
    """获取文章详情."""
    for c in DOCS_CATEGORIES:
        for a in c["articles"]:
            if a["id"] == article_id:
                return {
                    "id": a["id"],
                    "title": a["title"],
                    "category": a["category"],
                    "tags": a["tags"],
                    "content": a["content"],
                    "category_name": c["name"],
                }
    return None


def search_articles(query: str) -> list[dict[str, Any]]:
    """搜索文章."""
    results = []
    q = query.lower()
    for c in DOCS_CATEGORIES:
        for a in c["articles"]:
            if (
                q in a["title"].lower()
                or q in a["content"].lower()
                or any(q in tag.lower() for tag in a["tags"])
            ):
                results.append(
                    {
                        "id": a["id"],
                        "title": a["title"],
                        "category": a["category"],
                        "category_name": c["name"],
                        "tags": a["tags"],
                        "snippet": a["content"][:200],
                    }
                )
    return results
