/**
 * 玄鲸量化交易系统 - 统一 API 客户端
 *
 * 封装 fetch 调用，统一错误处理与响应类型转换
 */

import type { ApiResponse } from '@/types';

const API_BASE = '/api';

/**
 * 通用请求方法
 */
async function request<T>(
  path: string,
  options?: RequestInit
): Promise<ApiResponse<T>> {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });

    if (!res.ok) {
      const errorBody = await res.text().catch(() => '');
      return { success: false, error: `HTTP ${res.status}: ${errorBody}` };
    }

    const data: ApiResponse<T> = await res.json();
    return data;
  } catch (err) {
    return {
      success: false,
      error: err instanceof Error ? err.message : '网络请求失败',
    };
  }
}

/** GET 请求 */
export async function get<T>(path: string): Promise<ApiResponse<T>> {
  return request<T>(path);
}

/** POST 请求 */
export async function post<T>(
  path: string,
  body?: unknown
): Promise<ApiResponse<T>> {
  return request<T>(path, {
    method: 'POST',
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

/** PUT 请求 */
export async function put<T>(
  path: string,
  body?: unknown
): Promise<ApiResponse<T>> {
  return request<T>(path, {
    method: 'PUT',
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

/** PATCH 请求 */
export async function patch<T>(
  path: string,
  body?: unknown
): Promise<ApiResponse<T>> {
  return request<T>(path, {
    method: 'PATCH',
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

/** DELETE 请求 */
export async function del<T>(path: string): Promise<ApiResponse<T>> {
  return request<T>(path, { method: 'DELETE' });
}

// ============================================================
// 行情 API
// ============================================================

export async function fetchKlines(params: {
  exchange_slug: string;
  symbol: string;
  timeframe: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}) {
  return post('/market/klines/fetch', params);
}

export async function getKlines(params: {
  exchange_slug: string;
  symbol: string;
  timeframe: string;
  limit?: number;
}) {
  const qs = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v != null) as [string, string][]
  ).toString();
  return get(`/market/klines?${qs}`);
}

export async function getTicker(params: {
  exchange_slug: string;
  symbol: string;
}) {
  const qs = new URLSearchParams(params).toString();
  return get(`/market/ticker?${qs}`);
}

export async function getExchangeInfo(exchangeSlug: string) {
  return get(`/market/exchange-info?exchange_slug=${exchangeSlug}`);
}

// ============================================================
// 交易对规则 API
// ============================================================

export async function getInstrumentRules(exchangeSlug?: string) {
  const qs = exchangeSlug ? `?exchange_slug=${exchangeSlug}` : '';
  return get(`/instruments/rules${qs}`);
}

export async function syncInstrumentRules(exchangeSlug: string, marketType = 'spot') {
  return post('/instruments/rules/sync', { exchange_slug: exchangeSlug, market_type: marketType });
}

// ============================================================
// 策略版本 API
// ============================================================

export async function getStrategyVersions(strategyId: string) {
  return get(`/strategies/${strategyId}/versions`);
}

export async function createStrategyVersion(
  strategyId: string,
  params: { params_json?: Record<string, unknown>; code?: string; change_note?: string }
) {
  return post(`/strategies/${strategyId}/versions`, params);
}

export async function publishStrategyVersion(
  strategyId: string,
  versionId: string,
  changeNote?: string
) {
  return post(`/strategies/${strategyId}/versions/${versionId}/publish`, { change_note: changeNote });
}

export async function archiveStrategyVersion(strategyId: string, versionId: string) {
  return post(`/strategies/${strategyId}/versions/${versionId}/archive`);
}

export async function rollbackStrategyVersion(strategyId: string, versionId: string) {
  return post(`/strategies/${strategyId}/versions/${versionId}/rollback`);
}

// ============================================================
// 监控 API
// ============================================================

export async function getSystemHealth() {
  return get('/monitoring/health');
}

export async function getComponentStatus() {
  return get('/monitoring/status');
}

// ============================================================
// 订单执行 API
// ============================================================

export async function submitOrder(params: {
  account_id: string;
  symbol: string;
  side: 'buy' | 'sell';
  order_type: 'market' | 'limit';
  quantity: number;
  price?: number;
  is_paper?: boolean;
  market_type?: string;
  leverage?: number;
  strategy_id?: string;
}) {
  return post('/orders', params);
}

export async function cancelOrder(orderId: string) {
  return del(`/orders/${orderId}/cancel`);
}

export async function syncOrder(orderId: string) {
  return post(`/orders/${orderId}/sync`);
}

export async function syncAllOrders(accountId: string) {
  return post(`/orders/sync-all?account_id=${accountId}`);
}

// ============================================================
// 持仓同步 API
// ============================================================

export async function syncPositions(accountId: string) {
  return post(`/positions/sync?account_id=${accountId}`);
}

export async function syncBalance(accountId: string) {
  return post(`/positions/balance-sync?account_id=${accountId}`);
}

export async function syncOrderStatus(accountId: string) {
  return post(`/positions/order-sync?account_id=${accountId}`);
}
