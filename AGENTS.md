# AGENTS.md - 玄鲸量化交易系统

## 项目概览

玄鲸量化交易系统 V1 — 专业级多交易所加密货币自动量化交易平台。

### 架构
- **后端**: Python FastAPI + SQLAlchemy 2.0 + asyncpg
- **前端**: React 19 + TypeScript + Ant Design 5 + Next.js 16
- **数据库**: PostgreSQL (Supabase)
- **包管理**: pnpm (前端), pip (后端)

### 核心原则
1. **策略层不关心交易所差异** — 统一通过 `ExchangeAdapter` 接口交互
2. **所有交易必须经过风控** — `evaluate_risk()` 在订单提交前强制校验
3. **实盘默认关闭** — Account mode 默认 testnet，需显式开启 live
4. **API Key 加密存储** — AES-256-GCM，不明文显示，只展示掩码

## 目录结构

```
├── backend/                     # Python FastAPI 后端
│   ├── app/
│   │   ├── api/                 # API 路由 (13个端点)
│   │   ├── core/                # 配置、安全、加密
│   │   ├── db/                  # 数据库连接
│   │   ├── models/              # SQLAlchemy ORM 模型 (13张表)
│   │   ├── schemas/             # Pydantic v2 请求/响应模型
│   │   ├── exchanges/           # 交易所适配器 (ccxt)
│   │   ├── strategies/          # 策略引擎与模板
│   │   ├── risk/                # 风控引擎 (5层)
│   │   ├── execution/           # 执行引擎
│   │   ├── backtest/            # 回测引擎
│   │   ├── paper/               # 模拟盘 PaperBroker
│   │   ├── workers/             # Celery Worker
│   │   └── services/            # 业务逻辑
│   ├── alembic/                 # 数据库迁移
│   ├── main.py                  # FastAPI 入口
│   └── requirements.txt
├── src/                         # Next.js 前端
│   ├── app/
│   │   ├── (dashboard)/         # 带侧边栏布局页面
│   │   │   └── dashboard/       # 9个子页面
│   │   └── layout.tsx
│   ├── components/              # UI 组件
│   └── server.ts               # 自定义服务器 (含API代理)
├── scripts/                     # 启动/构建脚本
└── .coze                        # 项目配置
```

## 数据库表清单（13张表）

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

## 构建和测试命令

- 前端开发: `pnpm run dev`
- 后端开发: `cd backend && python3 -m uvicorn main:app --port 8000 --reload`
- 前端构建: `pnpm run build`
- 类型检查: `pnpm ts-check`
- Lint: `pnpm lint`
- Python语法检查: `cd backend && python3 -c "from main import app; print('OK')"`

## 编码规范

### 后端 (Python)
- Python 3.12+，严格类型注解
- SQLAlchemy 2.0 Mapped 类型
- Pydantic v2 model_validate/model_dump
- snake_case 全局
- async/await 异步数据库操作
- API 路由必须处理 {data, error}

### 前端 (TypeScript)
- 严格 TypeScript，禁止隐式 any
- 统一使用 'use client' + Ant Design
- 状态管理使用 useState + fetch
- API 调用统一通过 /api/* 前缀（服务器代理到 FastAPI:8000）

## API 代理

前端 `server.ts` 将 `/api/*` 请求代理到 `http://127.0.0.1:{API_PORT}` (默认8000)
Next.js rewrites 作为备用代理方案
