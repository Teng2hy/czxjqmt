# 玄鲸量化交易系统 V1

专业级多交易所加密货币自动量化交易平台。

> ⚠️ **风险提示**：加密货币交易具有高风险，本系统仅供学习和研究使用。实盘交易可能导致资金损失，请谨慎使用。系统默认关闭实盘交易，需手动开启。

## 功能特性

### 核心交易
- **多交易所支持** — 通过 ExchangeAdapter 统一接口，已适配 Gate.io (Spot + USDT永续 + TestNet)
- **完整下单链路** — OrderIntent → 风控检查 → 精度修正 → 交易所下单 → 状态同步 → 持仓更新
- **模拟盘** — 内置 PaperBroker，无需实盘即可测试策略
- **TestNet 支持** — Gate.io TestNet 环境，零风险测试真实下单流程

### 策略引擎
- **6种策略模板** — 网格/MACD/布林带/RSI/均线交叉/趋势回踩VWAP ATR
- **趋势回踩VWAP ATR** — EMA20/50/200 + VWAP + ATR14 + RSI14 + VolumeMA20，7项做多条件
- **策略版本管理** — draft→published→archived 状态机，支持回滚
- **回测引擎** — 收益率/最大回撤/胜率/盈亏比/夏普比率

### 风控系统
- **5层风控** — 账户级(7规则)/交易所级(4规则)/策略级(7规则)/交易对级(5规则)/订单级(10规则)
- **4级熔断** — alert→pause_new→pause_all→emergency_close 分级保护
- **实盘防护(LiveGuard)** — 小资金默认限制，10项实盘启动条件检查
- **API Key 加密** — AES-256-GCM 加密存储，只展示掩码

### 前端界面
- **暗色专业界面** — 深海墨色调，Ant Design 5 组件库
- **11个功能页面** — 控制台/行情/策略/订单/持仓/风控/回测/模拟盘/日志/设置/交易所
- **K线图表** — ECharts K线图 + 多周期切换
- **实时行情** — SSE 推送实时 Ticker 数据
- **完整订单管理** — 下单/撤单/同步/状态追踪

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3.12 + FastAPI + SQLAlchemy 2.0 + asyncpg |
| 前端 | React 19 + TypeScript + Next.js 16 + Ant Design 5 |
| 数据库 | PostgreSQL 16 (Supabase) |
| 缓存 | Redis 7 |
| 任务队列 | Celery 5 + APScheduler |
| 交易所 | ccxt (Gate.io 适配) |
| 部署 | Docker Compose |

## 快速开始 (Docker)

```bash
# 1. 克隆项目
git clone <repo-url> && cd xuanjing-quant

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 设置数据库密码和加密密钥

# 3. 启动所有服务
docker-compose up -d

# 4. 初始化数据库
docker-compose exec backend python init_db.py

# 5. 访问系统
# 前端: http://localhost:5000
# 后端 API: http://localhost:8000/docs
```

## 本地开发

### 前置依赖
- Node.js 20+ & pnpm 9+
- Python 3.12+
- PostgreSQL 16+
- Redis 7+ (可选, 用于 Celery)

### 启动步骤

```bash
# 1. 安装前端依赖
pnpm install

# 2. 安装后端依赖
pip install -r backend/requirements.txt

# 3. 初始化数据库
python backend/init_db.py

# 4. 启动开发服务器 (同时启动 FastAPI + Next.js)
pnpm dev
```

前端运行在 http://localhost:5000，后端 API 运行在 http://localhost:8000。

### 单独启动

```bash
# 后端
cd backend && python -m uvicorn main:app --port 8000 --reload

# 前端
pnpm dev

# Celery Worker
cd backend && celery -A app.workers.celery_app worker --loglevel=info
```

## 项目结构

```
├── backend/                     # Python FastAPI 后端
│   ├── app/
│   │   ├── api/                 # API 路由 (18个端点组)
│   │   ├── core/                # 配置、安全、加密
│   │   ├── db/                  # 数据库连接
│   │   ├── models/              # SQLAlchemy ORM (14张表)
│   │   ├── schemas/             # Pydantic v2 模型
│   │   ├── exchanges/           # 交易所适配器 (ccxt + Gate.io)
│   │   ├── strategies/          # 策略引擎与模板
│   │   ├── risk/                # 5层风控引擎
│   │   ├── execution/           # 订单状态机
│   │   ├── backtest/            # 回测引擎
│   │   ├── paper/               # 模拟盘 PaperBroker
│   │   ├── services/            # 业务逻辑层
│   │   └── workers/             # Celery + APScheduler
│   ├── alembic/                 # 数据库迁移
│   ├── init_db.py               # 数据库初始化脚本
│   └── requirements.txt
├── src/                         # Next.js 前端
│   ├── app/(dashboard)/         # 带侧边栏布局 (11个页面)
│   ├── components/              # UI 组件
│   ├── lib/api-client.ts        # 统一 API 客户端
│   └── types/index.ts           # TypeScript 类型定义
├── docker-compose.yml
├── Dockerfile
├── .env.example
└── scripts/                     # 启动/构建脚本
```

详细架构说明见 [ARCHITECTURE.md](./ARCHITECTURE.md)，部署指南见 [DEPLOYMENT.md](./DEPLOYMENT.md)，API 文档见 [API.md](./API.md)。

## 安全警告

1. **实盘交易默认关闭** — Account mode 默认 testnet，LiveGuard 需显式开启
2. **API Key 加密存储** — AES-256-GCM，不明文显示，只展示掩码
3. **小资金防护** — LiveGuard 默认限制杠杆2x/单笔0.5%/日亏2%
4. **5层风控** — 每笔订单必须经过全部5层风控检查
5. **4级熔断** — API失败/WS断开/状态不一致等自动触发熔断保护
6. **ENCRYPTION_KEY 必须修改** — 生产环境务必使用随机生成的密钥

## License

MIT
