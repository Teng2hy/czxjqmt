# AGENTS.md - 玄鲸量化交易系统

## 项目概览

玄鲸量化交易系统 V1 — 专业级多交易所加密货币自动量化交易平台。

### 架构
- **后端**: Python FastAPI + SQLAlchemy 2.0 + asyncpg
- **前端**: React 19 + TypeScript + Ant Design 5 + Next.js 16
- **数据库**: PostgreSQL (Supabase)
- **包管理**: pnpm (前端), pip (后端)
- **部署**: Docker Compose (backend + frontend + postgres + redis + worker + nginx)
- **数据库迁移**: Alembic

### 核心原则
1. **策略层不关心交易所差异** — 统一通过 `ExchangeAdapter` 接口交互
2. **所有交易必须经过风控** — `evaluate_risk()` 在订单提交前强制校验（5层风控）
3. **实盘默认关闭** — Account mode 默认 testnet，LiveGuard 需显式开启
4. **API Key 加密存储** — AES-256-GCM，不明文显示，只展示掩码
5. **订单全生命周期审计** — 每个状态变更均记录 AuditLog
6. **熔断分级保护** — 4级熔断机制，从告警到紧急平仓
7. **小资金实盘防护** — LiveGuard 默认限制杠杆/仓位/亏损

## 目录结构

```
├── backend/                     # Python FastAPI 后端
│   ├── app/
│   │   ├── api/                 # API 路由 (24个端点组)
│   │   ├── core/                # 配置、安全、加密、中间件、限流、缓存
│   │   ├── db/                  # 数据库连接
│   │   ├── models/              # SQLAlchemy ORM 模型 (17张表)
│   │   ├── schemas/             # Pydantic v2 请求/响应模型
│   │   ├── exchanges/           # 交易所适配器 (ccxt + Gate.io + OKX + Bybit)
│   │   ├── strategies/          # 策略引擎与模板
│   │   │   ├── __init__.py      # StrategyTemplate基类 + TEMPLATES注册
│   │   │   ├── trend_pullback_vwap_atr.py  # 趋势回踩VWAP ATR策略
│   │   │   ├── grid_strategy.py       # 网格策略
│   │   │   ├── bollinger_strategy.py  # 布林带策略
│   │   │   ├── ma_cross_strategy.py   # 均线交叉策略
│   │   │   ├── martingale_strategy.py # 马丁格尔策略
│   │   │   ├── dca_strategy.py        # 定投策略
│   │   │   ├── arbitrage_strategy.py  # 套利策略基础
│   │   │   └── custom_sdk.py          # 自定义策略SDK(BaseStrategy)
│   │   ├── risk/                # 风控引擎 (5层)
│   │   ├── execution/           # 订单状态机
│   │   ├── backtest/            # 回测引擎
│   │   ├── paper/               # 模拟盘 PaperBroker
│   │   ├── workers/             # Celery Worker + APScheduler
│   │   └── services/            # 业务逻辑层
│   │       ├── audit.py         # 审计日志服务
│   │       ├── circuit_breaker.py # 熔断器(4级分级)
│   │       ├── execution.py     # 执行引擎 (OrderIntent→风控→精度→下单)
│   │       ├── live_guard.py    # 实盘防护(LiveGuard)
│   │       ├── alerting.py      # 告警引擎(4级告警+10项默认规则+静默聚合)
│   │       ├── performance.py   # 绩效归因(收益/风险/交易统计/策略贡献度)
│   │       ├── market.py        # K线下载/行情采集
│   │       ├── monitoring.py    # 健康检查+系统状态
│   │       ├── position.py      # 持仓/余额同步
│   │       ├── precision.py     # 精度校验与修正
│   │       ├── sse_market.py    # SSE实时行情推送
│   │       ├── strategy.py      # 策略版本管理
│   │       ├── symbol.py        # 交易对格式映射
│   │       ├── notifications.py # 多通道通知服务(站内/Webhook/邮件)
│   │       ├── copy_trade.py    # 信号复制跟随引擎
│   │       ├── arbitrage.py     # 跨交易所套利基础(价差监控/机会发现)
│   │       └── open_api.py      # API开放平台(密钥管理/鉴权)
│   │       ├── ai_assistant.py  # AI策略助手(LLM集成/自然语言生成策略/智能优化/行情分析)
│   │       ├── docs_center.py   # 文档中心(分类/文章/搜索)
│   │       └── user_experience.py # 用户体验(新手引导/快捷键)
│   ├── alembic/                # 数据库迁移
│   ├── init_db.py              # 数据库初始化脚本
│   ├── main.py                  # FastAPI 入口 (含默认风控规则初始化)
│   └── requirements.txt
├── src/                         # Next.js 前端
│   ├── components/             # 通用组件 (NotificationProvider/PageWrapper)
│   ├── app/
│   │   ├── (dashboard)/         # 带侧边栏布局页面
│   │   │   └── dashboard/       # 16个子页面
│   │   │       ├── page.tsx     # 控制台
│   │   │       ├── screen/      # 数据大屏(全屏模式+echarts图表)
│   │   │       ├── monitoring/  # 系统监控(组件状态+告警+熔断器)
│   │   │       ├── appearance/  # 主题与个性化(明暗/涨跌颜色/刷新频率)
│   │   │       ├── trading/    # 实盘交易(快速下单/持仓/委托/资产)
│   │   │       ├── funds/      # 资金管理(账户总览/资金明细/仓位管理)
│   │   │       ├── performance/ # 绩效分析(收益/风险/交易统计/图表)
│   │   │       ├── editor/      # 策略编辑器(Monaco Editor+文件树+配置)
│   │   │       ├── strategy-market/ # 策略市场(卡片流+筛选+订阅)
│   │   │       ├── copy-trade/  # 信号复制跟随(信号源/跟随者/广场)
│   │   │       ├── arbitrage/   # 跨交易所套利(价差监控/机会发现)
│   │   │       ├── market/      # 行情图表 (K线+实时行情)
│   │   │       ├── orders/      # 订单管理 (下单/撤单/同步)
│   │   │       ├── risk/        # 风控+熔断+实盘防护
│   │   │       ├── settings/    # 系统设置 (API Key管理)
│   │   │       └── ...          # 其余子页面
│   │   └── layout.tsx
│   ├── components/              # UI 组件
│   ├── lib/api-client.ts        # 统一API客户端
│   ├── types/index.ts           # 全局类型定义
│   └── server.ts               # 自定义服务器 (含API代理)
├── scripts/                     # 启动/构建脚本
├── Dockerfile                   # 多阶段Docker构建
├── docker-compose.yml           # Docker Compose编排(6服务)
├── .env.example                 # 环境变量模板
├── alembic.ini                  # Alembic配置
├── README.md                    # 项目说明
├── ARCHITECTURE.md              # 架构文档
├── DEPLOYMENT.md                # 部署文档
├── API.md                       # API文档
└── .coze                        # 项目配置
```

## 数据库表清单（14张表）

| 表名 | 用途 | 模型文件 |
|------|------|----------|
| exchanges | 交易所配置 | models/exchange.py |
| accounts | 交易账户 | models/account.py |
| api_keys | 加密API密钥 | models/account.py |
| klines | 历史K线数据 | models/kline.py |
| strategies | 策略定义 | models/strategy.py |
| strategy_versions | 策略版本历史 | models/strategy.py |
| order_intents | 订单意图（风控前） | models/order.py |
| orders | 实际订单 | models/order.py |
| positions | 持仓 | models/position.py |
| risk_rules | 风控规则 | models/risk.py |
| risk_events | 风控事件 | models/risk.py |
| backtest_results | 回测结果 | models/backtest.py |
| audit_logs | 审计日志 | models/audit.py |
| instrument_rules | 交易对精度规则 | models/instrument.py |

## API 端点清单

| 路径 | 方法 | 功能 |
|------|------|------|
| /api/dashboard | GET | 控制台统计 |
| /api/dashboard/pro | GET | 大屏Pro数据(净值/持仓分布/盈亏/回撤/告警/策略表现) |
| /api/exchanges | GET/POST | 交易所列表/创建 |
| /api/accounts | GET/POST | 账户列表/创建(含API Key加密) |
| /api/accounts/{id} | DELETE | 删除账户 |
| /api/accounts/{id}/keys | GET | 查看API Key掩码 |
| /api/strategies | GET/POST | 策略列表/创建 |
| /api/strategies/templates | GET | 策略模板列表 |
| /api/strategies/{id}/versions | GET/POST | 策略版本列表/创建 |
| /api/orders | GET/POST | 订单列表/提交(含完整执行链路) |
| /api/orders/intent | POST | 创建订单意图 |
| /api/orders/{id}/cancel | DELETE | 取消订单 |
| /api/orders/{id}/sync | POST | 同步订单状态 |
| /api/orders/sync-all | POST | 批量同步订单 |
| /api/orders/ticker | GET | 获取缓存行情 |
| /api/orders/ticker-stream | GET(SSE) | 实时行情SSE流 |
| /api/positions | GET | 持仓列表 |
| /api/positions/sync | POST | 同步持仓 |
| /api/positions/balance-sync | POST | 同步余额 |
| /api/risk/rules | GET/POST | 风控规则 |
| /api/risk/rules/{id} | PATCH | 更新风控规则 |
| /api/risk/rules/ensure-defaults | POST | 确保默认风控规则存在 |
| /api/risk/events | GET | 风控事件 |
| /api/circuit-breaker/status | GET | 熔断器状态 |
| /api/circuit-breaker/trigger | POST | 手动触发熔断 |
| /api/circuit-breaker/resolve | POST | 手动恢复熔断 |
| /api/circuit-breaker/pause | POST | 一键暂停交易 |
| /api/circuit-breaker/resume | POST | 一键恢复交易 |
| /api/live-guard/status | GET | 实盘防护状态 |
| /api/live-guard/enable | POST | 开启实盘交易 |
| /api/live-guard/disable | POST | 关闭实盘交易 |
| /api/live-guard/emergency-stop | POST | 一键紧急停止 |
| /api/backtest | GET/POST | 回测结果/运行 |
| /api/paper | GET | 模拟盘状态 |
| /api/paper/orders | POST | 模拟盘下单 |
| /api/paper/reset | POST | 重置模拟盘 |
| /api/logs | GET | 审计日志(分页) |
| /api/logs/order/{id} | GET | 订单审计轨迹 |
| /api/market/klines | GET | K线数据查询 |
| /api/market/klines/fetch | POST | K线下载任务 |
| /api/market/ticker | GET | 实时行情 |
| /api/market/exchange-info | GET | 交易所信息 |
| /api/instruments/rules | GET/POST | 交易对规则 |
| /api/instruments/rules/sync | POST | 同步交易对规则 |
| /api/monitoring/health | GET | 健康检查 |
| /api/monitoring/system | GET | 系统详细状态(DB/Redis/WS/熔断器/连接池/告警统计) |
| /api/monitoring/alerts | GET | 告警列表(分页+级别过滤) |
| /api/monitoring/circuit-breakers | GET | 熔断器状态列表 |
| /api/monitoring/circuit-breakers/{name}/reset | POST | 重置指定熔断器 |
| /api/alerting/alerts | GET | 告警服务告警列表 |
| /api/alerting/stats | GET | 告警统计(各级别计数+活跃规则数) |
| /api/alerting/test | POST | 发送测试告警 |
| /api/alerting/clear | DELETE | 清空告警 |
| /api/performance/portfolio | GET | 绩效归因(收益/风险/交易统计/图表数据) |
| /api/performance/strategy-contribution | GET | 策略贡献度分析 |
| /api/fund/overview/{account_id} | GET | 账户资金总览(资产/可用/冻结/持仓市值) |
| /api/fund/flow | GET | 资金流水(分页+类型/时间筛选) |
| /api/fund/positions/{account_id} | GET | 持仓明细(含未实现盈亏/止损止盈) |
| /api/live/enable | POST | 开启实盘(含二次确认密码) |
| /api/live/disable | POST | 关闭实盘 |
| /api/live/checklist/{account_id} | GET | 实盘启动条件检查清单 |
| /api/live/emergency-stop | POST | 一键紧急停止(平仓+暂停) |
| /api/strategy-instances | POST | 创建策略实例(绑定模板+参数+交易所) |
| /api/strategy-instances/{id}/start | POST | 启动策略实例 |
| /api/strategy-instances/{id}/pause | POST | 暂停策略实例 |
| /api/strategy-instances/{id}/stop | POST | 停止策略实例 |
| /api/strategy-instances/{id}/params | PATCH | 更新策略参数(版本管理) |
| /api/strategy-editor/templates | GET | 策略编辑器模板列表 |
| /api/strategy-editor/validate | POST | 策略代码验证(语法+安全+结构) |
| /api/strategy-editor/sandbox | POST | 策略沙箱执行 |
| /api/strategy-market | GET | 策略市场列表(筛选/搜索/排序) |
| /api/strategy-market/{id} | GET | 策略市场详情 |
| /api/strategy-market/subscribe | POST | 订阅策略 |
| /api/notifications | GET | 通知列表(分页) |
| /api/notifications/mark-read | POST | 标记已读 |
| /api/notifications/clear | POST | 清空通知 |
| /api/notifications/rules | GET | 通知规则列表 |
| /api/notifications/rules/{event_type} | PATCH | 更新通知规则 |
| /api/notifications/stats | GET | 通知统计 |
| /api/notifications/test | POST | 发送测试通知 |
| /api/backtest/compare | POST | 回测对比 |
| /api/backtest/walk-forward | POST | Walk Forward分析 |
| /api/copy-trade/sources | GET/POST | 信号源列表/创建 |
| /api/copy-trade/sources/{id} | GET/PATCH/DELETE | 信号源详情/更新/删除 |
| /api/copy-trade/follow | POST | 跟随信号源 |
| /api/copy-trade/followers/{id} | PATCH/DELETE | 更新/取消跟随 |
| /api/copy-trade/signals | GET | 信号日志 |
| /api/arbitrage/opportunities | GET | 套利机会列表 |
| /api/arbitrage/spread-history | POST | 价差历史查询 |
| /api/open/keys | GET/POST | API Key列表/创建 |
| /api/open/keys/{id} | DELETE | 撤销API Key |
| /api/ai/chat | POST(SSE) | AI对话(SSE流式) |
| /api/ai/generate-strategy | POST | 自然语言生成策略代码 |
| /api/ai/optimize-strategy | POST | 策略智能优化建议 |
| /api/ai/analyze-market | POST | 行情智能分析 |
| /api/docs/categories | GET | 文档分类列表 |
| /api/docs/categories/{id}/articles | GET | 分类下文章列表 |
| /api/docs/articles/{id} | GET | 文章详情 |
| /api/docs/search | GET | 文档搜索 |
| /api/ux/guide/steps | GET | 新手引导步骤 |
| /api/ux/guide/dismiss | POST | 关闭新手引导 |
| /api/ux/shortcuts | GET | 快捷键列表 |

## 订单执行流程

```
策略信号 → OrderIntent → LiveGuard检查 → 风控评估(5层) → 精度修正 → 交易所下单 → 状态同步 → 持仓更新
                                                    ↓
                                            熔断器检查 → AuditLog记录
```

- `ExecutionService.submit_order()` 编排完整链路
- 风控拒绝的订单仍创建 Order 记录(status=rejected)
- 精度修正失败时降级使用原始参数
- 模拟盘订单直接由 PaperBroker 处理
- LiveGuard 在风控之前拦截实盘订单

## 5层风控系统

| 层级 | 检查项 | 默认规则 |
|------|--------|----------|
| 账户级 | 日最大亏损/最大回撤/持仓数/策略数/合约/做空/实盘 | 2%亏损,5%回撤,3持仓,3策略,禁合约/做空/实盘 |
| 交易所级 | 资金占用/日亏损/持仓数/订单频率 | 50%资金,5%亏损,10持仓,60次/分 |
| 策略级 | 资金比例/亏损比例/回撤/交易次数/连亏暂停 | 30%资金,5%亏损,10%回撤,50次/日,3连亏暂停 |
| 交易对级 | 仓位比例/订单金额/滑点/黑名单/暂停 | 20%仓位,10000金额,0.3%滑点 |
| 订单级 | 余额/仓位/杠杆/止损/滑点/重复/行情/频率/最小量/最大杠杆 | 逐项检查 |

- `evaluate_risk()` 函数按层遍历所有 is_active 规则
- 规则存储在 risk_rules 表，支持 API 动态配置
- 风控事件记录到 risk_events 表

## 熔断系统 (CircuitBreaker)

4级分级：alert(告警) → pause_new(暂停开仓) → pause_all(全暂停) → emergency_close(紧急平仓)

| 触发条件 | 一级阈值 | 二级阈值 | 三级阈值 | 四级阈值 |
|----------|----------|----------|----------|----------|
| API连续失败 | 3次 | 5次 | 10次 | - |
| WS断开(秒) | 10s | 30s | - | - |
| 订单状态UNKNOWN | - | 1次 | - | - |
| 订单状态不一致 | 1次 | 3次 | - | - |
| 权益异常波动 | - | - | 1次 | - |
| 策略连续报错 | 3次 | 5次 | 10次 | - |
| 交易所拒单过多 | 3次 | 5次 | - | - |

- 熔断状态通过 `circuit_breaker` 单例管理
- 支持手动触发/恢复，暂停/恢复交易
- 所有熔断事件记录审计日志

## 实盘防护 (LiveGuard)

默认限制：
- 最大资金: $10,000
- 最大杠杆: 2x
- 单笔风险: 0.5%
- 日最大亏损: 2%
- 连亏暂停: 3次
- 禁止马丁加仓/亏损加仓/无止损开仓

实盘启动条件（10项检查）：
1. ENABLE_LIVE_TRADING=true 2. 用户二次确认 3. API Key无提现权限
4. 风控配置完整 5. 策略已发布 6. 回测通过
7. 模拟盘运行24h 8. TestNet通过 9. 持仓已同步 10. 无异常告警

## 策略模板

| 类型 | 名称 | 文件 |
|------|------|------|
| grid | 网格策略 | strategies/__init__.py |
| macd | MACD策略 | strategies/__init__.py |
| bollinger | 布林带策略 | strategies/__init__.py |
| rsi | RSI策略 | strategies/__init__.py |
| ma_cross | 均线交叉 | strategies/__init__.py |
| trend_pullback_vwap_atr | 趋势回踩VWAP ATR | strategies/trend_pullback_vwap_atr.py |
| martingale | 马丁格尔策略 | strategies/martingale_strategy.py |
| dca | 定投策略 | strategies/dca_strategy.py |
| arbitrage | 套利策略 | strategies/arbitrage_strategy.py |

- 趋势回踩VWAP ATR策略: EMA20/50/200 + VWAP + ATR14 + RSI14 + VolumeMA20
- 做多条件: 大趋势向上+回踩+放量确认+盈亏比≥1.5
- 止损: 1.5x ATR, 止盈: 2x ATR
- 马丁格尔策略: 网格加仓+止盈触发+最大层数限制+风控参数
- 定投策略: 定期定额+智能估值定投+定投计划管理+收益统计
- 套利策略: 期现套利+跨交易所价差监控+对冲比例计算

## 构建和测试命令

- 前端开发: `pnpm run dev`
- 后端开发: `cd backend && python3 -m uvicorn main:app --port 8000 --reload`
- 前端构建: `pnpm run build`
- 类型检查: `pnpm ts-check`
- Lint: `pnpm lint`
- Python语法检查: `cd backend && python3 -c "from main import app; print('OK')"`
- Docker部署: `docker-compose up -d`
- 数据库迁移: `cd backend && alembic upgrade head`
- 数据库初始化: `cd backend && python3 init_db.py`

## 部署配置

- Dockerfile: 多阶段构建（backend + frontend + worker）
- docker-compose.yml: 6个服务（backend/frontend/postgres/redis/worker/nginx）
- .env.example: 环境变量模板（复制为.env使用）
- Alembic: 数据库版本迁移管理
- init_db.py: 首次启动数据库初始化（默认交易所+风控规则）

## 编码规范

### 后端 (Python)
- Python 3.12+，严格类型注解
- SQLAlchemy 2.0 Mapped 类型
- Pydantic v2 model_validate/model_dump
- snake_case 全局
- async/await 异步数据库操作
- API 路由必须返回 ApiResponse(data=..., error=...)
- 交易所适配器通过 `@register_adapter("slug")` 装饰器注册
- 中间件: ErrorHandlerMiddleware(统一错误响应) + RequestLoggingMiddleware(请求日志) + GzipMiddleware(响应压缩)
- 限流: RateLimiter (内存滑动窗口，默认60次/分钟)
- 缓存: cache_response/store_response (内存TTL缓存，Dashboard/Pro 10-15秒)
- CORS: 允许配置的前端域名

### 前端 (TypeScript)
- 严格 TypeScript，禁止隐式 any
- 统一使用 'use client' + Ant Design
- Ant Design 5: `valueStyle` 已废弃，使用 `styles={{ content: {...} }}`
- Ant Design 5: Spin `tip` 已废弃，使用 `description`
- 状态管理使用 useState + fetch
- API 调用统一通过 `/api/*` 前缀（服务器代理到 FastAPI:8000）
- 通知系统: NotificationProvider + useNotifications() 全局弹窗 + 多通道通知服务(站内/Webhook/邮件)
- 策略编辑器: Monaco Editor + BaseStrategy SDK + 沙箱执行 + 语法验证
- 策略市场: 卡片流布局 + 筛选/搜索/排序 + 一键订阅
- 页面加载: PageWrapper 组件统一 loading/error 状态
- 主题系统: ThemeProvider 支持明暗主题切换 + 涨跌颜色配置(红涨绿跌/绿涨红跌)
- 移动端适配: 底部Tab导航(768px以下) + 响应式栅格
- 使用 `src/lib/api-client.ts` 统一 API 客户端

## API 代理

前端 `server.ts` 将 `/api/*` 请求代理到 `http://127.0.0.1:{API_PORT}` (默认8000)
Next.js rewrites 作为备用代理方案

## 交易所适配器

- Gate.io: `backend/app/exchanges/gate.py` — 支持 Spot + USDT永续 + TestNet
- 适配器自动注册：首次调用 `get_adapter()` 或 `get_adapter_with_creds()` 时加载
- TestNet 模式：Account.mode == "testnet" 时使用 Gate TestNet URL

## 审计日志

- 所有订单生命周期事件自动记录 (order.intent/order.submitted/order.filled/order.cancelled等)
- AuditService.log_order_event() 便捷方法
- 审计日志查询支持按 resource_type/action_prefix/actor 过滤
- 熔断事件也记录审计日志 (circuit_breaker.triggered/circuit_breaker.resolved)

## 告警系统 (AlertingEngine)

4级告警：INFO → WARNING → ERROR → CRITICAL

默认规则（10项）：
| 规则类型 | 级别 | 默认阈值 |
|----------|------|----------|
| 连续亏损 | WARNING | 3次 |
| 策略异常 | ERROR | 5分钟3次 |
| 风控触发 | WARNING | 1次 |
| 熔断触发 | CRITICAL | 1次 |
| 权益波动 | WARNING | 5% |
| API失败 | ERROR | 5分钟5次 |
| WS断开 | WARNING | 30秒 |
| 日亏损 | WARNING | 2% |
| 订单超时 | WARNING | 60秒 |
| 系统错误 | CRITICAL | 1次 |

- 告警静默：同规则同目标默认5分钟内不重复告警
- 告警渠道：前端通知（邮件接口预留）
- AlertService 单例管理告警生命周期
