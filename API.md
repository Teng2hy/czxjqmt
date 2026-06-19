# API 文档

交互式 API 文档: http://localhost:8000/docs (Swagger UI)

## 通用格式

### 响应格式
```json
{
  "success": true,
  "data": <响应数据>,
  "error": null
}
```

### 错误响应
```json
{
  "success": false,
  "data": null,
  "error": "错误描述信息"
}
```

### 分页响应
```json
{
  "success": true,
  "data": {
    "data": [...],
    "total": 100,
    "page": 1,
    "page_size": 20
  }
}
```

## 接口列表

### 控制台
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/dashboard | 控制台统计数据 |

### 交易所
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/exchanges | 交易所列表 |
| POST | /api/exchanges | 添加交易所 |

### 账户
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/accounts | 账户列表(含API Key掩码) |
| POST | /api/accounts | 创建账户(含API Key加密) |
| DELETE | /api/accounts/{id} | 删除账户 |
| GET | /api/accounts/{id}/keys | 查看API Key掩码 |

### 策略
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/strategies | 策略列表(分页) |
| POST | /api/strategies | 创建策略 |
| GET | /api/strategies/templates | 策略模板列表 |
| GET | /api/strategies/{id}/versions | 策略版本列表 |
| POST | /api/strategies/{id}/versions | 创建策略版本 |

### 订单
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/orders | 订单列表(分页) |
| POST | /api/orders | 提交订单(含完整执行链路) |
| POST | /api/orders/intent | 创建订单意图 |
| DELETE | /api/orders/{id}/cancel | 取消订单 |
| POST | /api/orders/{id}/sync | 同步订单状态 |
| POST | /api/orders/sync-all | 批量同步订单 |
| GET | /api/orders/ticker | 获取缓存行情 |

### 持仓
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/positions | 持仓列表 |
| POST | /api/positions/sync | 同步持仓 |
| POST | /api/positions/balance-sync | 同步余额 |

### 风控
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/risk/rules | 风控规则列表 |
| POST | /api/risk/rules | 创建风控规则 |
| PATCH | /api/risk/rules/{id} | 更新风控规则 |
| POST | /api/risk/rules/ensure-defaults | 确保默认规则存在 |
| GET | /api/risk/events | 风控事件列表(分页) |

### 熔断器
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/circuit-breaker/status | 熔断器状态 |
| POST | /api/circuit-breaker/trigger | 手动触发熔断 |
| POST | /api/circuit-breaker/resolve | 手动恢复熔断 |
| POST | /api/circuit-breaker/pause | 一键暂停交易 |
| POST | /api/circuit-breaker/resume | 一键恢复交易 |

### 实盘防护
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/live-guard/status | 实盘防护状态 |
| GET | /api/live-guard/checklist | 实盘启动条件检查 |
| POST | /api/live-guard/enable | 开启实盘交易 |
| POST | /api/live-guard/disable | 关闭实盘交易 |
| POST | /api/live-guard/emergency-stop | 一键紧急停止 |

### 行情
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/market/klines | K线数据查询 |
| POST | /api/market/klines/fetch | K线下载任务 |
| GET | /api/market/ticker | 实时行情 |
| GET | /api/market/exchange-info | 交易所信息 |
| GET | /api/orders/ticker-stream | SSE实时行情流 |

### 交易对规则
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/instruments/rules | 交易对规则列表 |
| POST | /api/instruments/rules | 创建交易对规则 |
| POST | /api/instruments/rules/sync | 同步交易对规则 |

### 回测
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/backtest | 回测结果列表 |
| POST | /api/backtest | 运行回测 |

### 模拟盘
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/paper | 模拟盘状态 |
| POST | /api/paper/orders | 模拟盘下单 |
| POST | /api/paper/reset | 重置模拟盘 |

### 日志
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/logs | 审计日志(分页) |
| GET | /api/logs/order/{id} | 订单审计轨迹 |

### 监控
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/monitoring/health | 健康检查 |

## 错误码说明

| HTTP 状态码 | 含义 | 处理建议 |
|-------------|------|----------|
| 200 | 成功 | - |
| 400 | 请求参数错误 | 检查请求体格式 |
| 404 | 资源不存在 | 检查 ID 是否正确 |
| 405 | 方法不允许 | 检查 HTTP 方法 |
| 422 | 验证失败 | 检查 Pydantic 验证错误 |
| 500 | 服务器内部错误 | 查看后端日志 |

### 业务错误
API 返回 HTTP 200 但 `success: false`，常见错误:

| error 内容 | 说明 |
|------------|------|
| Exchange adapter not found: xxx | 交易所适配器未注册 |
| Account not found | 账户不存在 |
| Risk check failed: ... | 风控检查未通过 |
| Insufficient balance | 余额不足 |
| Order not found | 订单不存在 |
| LiveGuard: ... | 实盘防护拦截 |
| No cached data for this symbol | 无缓存行情数据 |
