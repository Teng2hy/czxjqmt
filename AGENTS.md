# AGENTS.md - 玄鲸量化交易系统

## 项目概览

玄鲸量化交易系统 V1 — 专业级多交易所加密货币自动量化交易平台。

### 核心原则
1. **策略层不关心交易所差异** — 统一通过 `IExchangeAdapter` 接口交互
2. **所有交易必须经过风控** — `evaluateRisk()` 在订单提交前强制校验
3. **实盘默认关闭** — Account mode 默认 testnet，需显式开启 live
4. **API Key 加密存储** — AES-256-CBC，不明文显示，只展示掩码

### 版本技术栈
- **Framework**: Next.js 16 (App Router)
- **Core**: React 19
- **Language**: TypeScript 5
- **UI 组件**: Ant Design 5
- **Styling**: Tailwind CSS 4 + Ant Design Token
- **Database**: Supabase (PostgreSQL)
- **包管理**: pnpm（严禁 npm/yarn）

## 目录结构

```
├── src/
│   ├── app/
│   │   ├── api/                     # 后端 API 路由
│   │   │   ├── dashboard/           # 控制台数据
│   │   │   ├── exchanges/           # 交易所 CRUD
│   │   │   ├── accounts/            # 账户 & API Key 管理
│   │   │   ├── market/              # 行情数据
│   │   │   ├── strategies/          # 策略 CRUD + 版本 + 模板
│   │   │   ├── orders/              # 订单管理
│   │   │   ├── positions/           # 持仓管理
│   │   │   ├── risk/                # 风控规则 & 事件
│   │   │   ├── backtest/            # 回测系统
│   │   │   ├── paper/               # 模拟盘
│   │   │   └── logs/                # 审计日志
│   │   ├── (dashboard)/             # 前端页面（带侧边栏布局）
│   │   │   ├── layout.tsx           # 侧边栏 + Ant Design Provider
│   │   │   └── dashboard/           # 9个子页面
│   │   └── layout.tsx               # 根布局
│   ├── lib/
│   │   ├── exchange/                # 交易所适配层
│   │   │   ├── base.ts              # IExchangeAdapter 接口定义
│   │   │   └── gate.ts              # Gate 交易所适配器 (ccxt)
│   │   ├── risk/                    # 风控引擎
│   │   │   └── engine.ts            # 五层风控评估
│   │   ├── order/                   # 订单状态机
│   │   │   └── state-machine.ts     # 状态转换验证
│   │   ├── backtest/                # 回测引擎
│   │   │   └── engine.ts            # K线回测 + 统计指标
│   │   ├── paper/                   # 模拟盘
│   │   │   └── broker.ts            # PaperBroker
│   │   ├── strategy/                # 策略模板
│   │   │   └── templates.ts         # 参数化模板定义
│   │   ├── crypto.ts                # API Key 加密/解密/掩码
│   │   ├── db.ts                    # Supabase 客户端封装
│   │   └── api-utils.ts             # API 响应工具
│   ├── storage/database/            # Supabase 数据库
│   │   ├── supabase-client.ts       # 客户端初始化
│   │   └── shared/schema.ts         # Drizzle 表定义
│   └── types/
│       └── index.ts                 # 全局类型定义
```

## 数据库表清单（15张表）

| 表名 | 用途 |
|------|------|
| exchanges | 交易所配置 |
| accounts | 交易账户 |
| api_keys | 加密API密钥 |
| klines | 历史K线数据 |
| strategies | 策略定义 |
| strategy_versions | 策略版本历史 |
| order_intents | 订单意图（风控前） |
| orders | 实际订单 |
| positions | 持仓 |
| risk_rules | 风控规则 |
| risk_events | 风控事件 |
| backtest_results | 回测结果 |
| audit_logs | 审计日志 |

## 构建和测试命令

- 开发：`pnpm run dev`
- 构建：`pnpm run build`
- 类型检查：`pnpm ts-check`
- Lint：`pnpm lint`

## 编码规范

- 严格 TypeScript，禁止隐式 any
- snake_case 数据库字段名（Supabase SDK 直接使用列名）
- API 路由必须检查 `{ data, error }` 并处理错误
- `.delete()` / `.update()` 必须带 filter
- 前端组件统一使用 `'use client'` + Ant Design
- 状态管理使用 useState + fetch，暂无全局状态库
