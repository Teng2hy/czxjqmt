# 系统架构

## 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                       Nginx (可选)                           │
│                    反向代理 + SSL                             │
└──────────────┬──────────────────────────┬───────────────────┘
               │                          │
       ┌───────▼───────┐         ┌────────▼────────┐
       │   Frontend     │         │    Backend       │
       │   Next.js      │──/api──▶│    FastAPI       │
       │   :5000        │  proxy  │    :8000         │
       └───────────────┘         └──┬───┬───┬───────┘
                                    │   │   │
                          ┌─────────┘   │   └──────────┐
                          │             │              │
                  ┌───────▼──────┐ ┌────▼────┐ ┌──────▼──────┐
                  │  PostgreSQL  │ │  Redis  │ │  Exchange   │
                  │  (Supabase)  │ │   :6379 │ │  Gate.io    │
                  └──────────────┘ └────┬────┘ └─────────────┘
                                        │
                                  ┌─────▼──────┐
                                  │   Celery    │
                                  │   Worker    │
                                  └────────────┘
```

## 模块职责

### 后端 (Python FastAPI)

| 模块 | 职责 | 关键文件 |
|------|------|----------|
| exchanges/ | 交易所适配器抽象层 | `__init__.py` (基类), `gate.py` (Gate.io) |
| strategies/ | 策略模板与信号生成 | `__init__.py` (6种模板), `trend_pullback_vwap_atr.py` |
| risk/ | 5层风控引擎 | `__init__.py` (33项默认规则) |
| execution/ | 订单状态机 | `__init__.py` (pending→submitted→filled/cancelled/rejected) |
| services/ | 业务逻辑层 | execution.py, audit.py, circuit_breaker.py, live_guard.py 等 |
| backtest/ | 回测引擎 | `__init__.py` (收益率/回撤/胜率/夏普) |
| paper/ | 模拟盘 | `__init__.py` (PaperBroker) |
| workers/ | 后台任务 | celery_app.py, tasks.py, scheduler.py |

### 前端 (Next.js + React)

| 模块 | 职责 |
|------|------|
| app/(dashboard)/ | 11个功能页面 (控制台/行情/策略/订单/持仓/风控/回测/模拟盘/日志/设置/交易所) |
| lib/api-client.ts | 统一 API 客户端，自动代理到后端 |
| types/index.ts | 全局 TypeScript 类型定义 |

## 核心流程

### 订单执行流程

```
策略信号 → OrderIntent → LiveGuard检查 → 风控评估(5层)
    → 精度修正(PrecisionNormalizer) → 交易所下单 → 状态同步
    → 持仓更新 → 审计日志记录

                        ┌── 风控拒绝 → Order(status=rejected) + 风控事件
                        ├── 精度失败 → 降级使用原始参数
                        ├── 模拟盘 → PaperBroker处理
                        └── 实盘 → ExchangeAdapter下单
```

### 风控评估流程

```
OrderIntent →
  Layer 1: 账户级 (7规则: 日亏损/回撤/持仓数/策略数/合约/做空/实盘)
  Layer 2: 交易所级 (4规则: 资金占用/日亏损/持仓数/频率)
  Layer 3: 策略级 (7规则: 资金比例/亏损/回撤/次数/连亏暂停)
  Layer 4: 交易对级 (5规则: 仓位/金额/滑点/黑名单/暂停)
  Layer 5: 订单级 (10规则: 余额/仓位/杠杆/止损/滑点/重复/行情/频率/最小量/最大杠杆)
→ 通过/拒绝(含原因)
```

### 熔断流程

```
触发条件 → 计数器累加 → 达到阈值 →
  Level 1 (alert): 记录日志 + 前端告警
  Level 2 (pause_new): 停止新开仓, 保留持仓和止损
  Level 3 (pause_all): 停止所有交易
  Level 4 (emergency_close): 平掉所有持仓(需开启)

恢复: 人工确认 → 手动恢复 → 重置计数器
```

### 实盘防护流程

```
开启实盘 → 10项条件检查:
  1. ENABLE_LIVE_TRADING=true
  2. 用户二次确认
  3. API Key无提现权限
  4. 风控配置完整
  5. 策略已发布
  6. 回测通过
  7. 模拟盘运行24h
  8. TestNet通过
  9. 持仓已同步
  10. 无异常告警
→ 全部通过 → 启用实盘(含默认限制)
```

## 数据流向

### K线数据流
```
Gate.io API → ccxt fetch_ohlcv → MarketService.fetch_klines
    → SQLAlchemy → klines表 → 回测引擎 / 前端K线图
```

### 实时行情流
```
Gate.io API → ccxt fetch_ticker → SSEMarketService
    → TickerCache (内存) → SSE推送 → 前端实时展示
```

### 订单数据流
```
前端下单 → /api/orders → ExecutionService.submit_order
    → RiskEngine.evaluate_risk → PrecisionNormalizer → GateAdapter.place_order
    → orders表 → 持仓更新 → 审计日志
```

## 多交易所架构

```
ExchangeAdapter (抽象基类)
├── GateAdapter (Gate.io实现)
│   ├── Spot 现货
│   ├── USDT永续合约
│   └── TestNet 模拟环境
└── [未来] BinanceAdapter, OKXAdapter ...

注册机制: @register_adapter("gate") 装饰器自动注册
延迟加载: 首次 get_adapter() 时 import 对应模块
```
