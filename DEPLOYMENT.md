# 部署指南

## Docker Compose 部署 (推荐)

### 前置要求
- Docker 20.10+
- Docker Compose v2+

### 步骤

```bash
# 1. 克隆项目
git clone <repo-url>
cd xuanjing-quant

# 2. 配置环境变量
cp .env.example .env

# 3. 修改关键配置
# - POSTGRES_PASSWORD: 数据库密码 (必须修改)
# - ENCRYPTION_KEY: API Key 加密密钥 (必须修改, 使用随机32字节字符串)
# - ENABLE_LIVE_TRADING: 实盘开关 (默认 false)

# 4. 构建并启动
docker-compose up -d --build

# 5. 初始化数据库
docker-compose exec backend python init_db.py

# 6. 验证服务
curl http://localhost:8000/health
curl http://localhost:5000
```

### 服务列表

| 服务 | 端口 | 说明 |
|------|------|------|
| frontend | 5000 | Next.js 前端 |
| backend | 8000 | FastAPI 后端 API |
| postgres | 5432 | PostgreSQL 数据库 |
| redis | 6379 | Redis 缓存/消息队列 |
| worker | - | Celery 后台任务 |

## 环境变量说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| POSTGRES_USER | xuanjing | 数据库用户名 |
| POSTGRES_PASSWORD | xuanjing_secret | 数据库密码 (**必须修改**) |
| POSTGRES_DB | xuanjing | 数据库名 |
| ENCRYPTION_KEY | (见.env) | API Key 加密密钥 (**必须修改**) |
| REDIS_URL | redis://localhost:6379/0 | Redis 连接 |
| CELERY_BROKER_URL | redis://localhost:6379/1 | Celery Broker |
| ENABLE_LIVE_TRADING | false | 实盘交易开关 |
| DEBUG | true | 调试模式 |
| API_PORT | 8000 | 后端端口 |
| PORT | 5000 | 前端端口 |

## 数据持久化

Docker Compose 使用命名卷持久化数据:

```bash
# 查看卷
docker volume ls | grep xuanjing

# 备份数据库
docker-compose exec postgres pg_dump -U xuanjing xuanjing > backup.sql

# 恢复数据库
cat backup.sql | docker-compose exec -T postgres psql -U xuanjing xuanjing
```

## 生产环境注意事项

1. **安全配置**
   - 修改所有默认密码
   - 使用随机生成的 ENCRYPTION_KEY
   - 不要暴露 PostgreSQL 和 Redis 端口到公网
   - 配置 HTTPS (通过 Nginx)

2. **Nginx 反向代理** (推荐)
   ```nginx
   server {
       listen 443 ssl http2;
       server_name your-domain.com;

       ssl_certificate /path/to/cert.pem;
       ssl_certificate_key /path/to/key.pem;

       location / {
           proxy_pass http://frontend:5000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
       }

       location /api/ {
           proxy_pass http://backend:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
       }
   }
   ```

3. **资源限制**
   - PostgreSQL: 建议最少 1GB 内存
   - Redis: 建议 256MB
   - Backend: 建议最少 512MB
   - Worker: 建议 512MB

4. **监控**
   - 使用 `/api/monitoring/health` 健康检查
   - 监控熔断器状态 `/api/circuit-breaker/status`
   - 监控日志 `/api/logs`

5. **备份策略**
   - 每日自动备份数据库
   - 备份 .env 配置文件
   - 测试恢复流程

## 本地开发部署

详见 README.md 中的「本地开发」章节。

### 仅使用 PostgreSQL (无 Docker)

```bash
# 安装 PostgreSQL
brew install postgresql@16  # macOS
# 或 apt install postgresql-16  # Ubuntu

# 创建数据库
createdb xuanjing

# 配置环境变量
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/xuanjing

# 初始化
python backend/init_db.py

# 启动后端
cd backend && python -m uvicorn main:app --port 8000 --reload
```
