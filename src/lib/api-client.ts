/**
 * 玄鲸量化交易系统 - 统一 API 客户端
 *
 * 封装 fetch 调用，统一错误处理与响应类型转换
 * - 统一错误码体系
 * - 请求超时控制
 * - 自动重试（可选）
 * - 请求去重（可选）
 */

import type { ApiResponse } from '@/types';

const API_BASE = '/api';
const DEFAULT_TIMEOUT = 30_000; // 30s

// ============================================================
// 错误码体系
// ============================================================

export enum ErrorCode {
  /** 网络请求失败 */
  NETWORK_ERROR = 'NETWORK_ERROR',
  /** 请求超时 */
  TIMEOUT = 'TIMEOUT',
  /** 服务端错误 (5xx) */
  SERVER_ERROR = 'SERVER_ERROR',
  /** 客户端错误 (4xx) */
  CLIENT_ERROR = 'CLIENT_ERROR',
  /** 未授权 */
  UNAUTHORIZED = 'UNAUTHORIZED',
  /** 禁止访问 */
  FORBIDDEN = 'FORBIDDEN',
  /** 资源不存在 */
  NOT_FOUND = 'NOT_FOUND',
  /** 请求频率限制 */
  RATE_LIMITED = 'RATE_LIMITED',
  /** 业务逻辑错误 */
  BUSINESS_ERROR = 'BUSINESS_ERROR',
  /** 请求被取消 */
  CANCELLED = 'CANCELLED',
}

export interface ApiError {
  code: ErrorCode;
  message: string;
  status?: number;
  detail?: string;
}

/** 从 HTTP 状态码推断错误码 */
function errorCodeFromStatus(status: number): ErrorCode {
  switch (status) {
    case 401: return ErrorCode.UNAUTHORIZED;
    case 403: return ErrorCode.FORBIDDEN;
    case 404: return ErrorCode.NOT_FOUND;
    case 429: return ErrorCode.RATE_LIMITED;
    default:
      return status >= 500 ? ErrorCode.SERVER_ERROR : ErrorCode.CLIENT_ERROR;
  }
}

/** 是否可重试的 HTTP 状态码 */
function isRetryableStatus(status: number): boolean {
  return status === 429 || status >= 500;
}

// ============================================================
// 请求配置
// ============================================================

interface RequestOptions {
  /** 请求超时（毫秒），默认 30000 */
  timeout?: number;
  /** 最大重试次数，默认 0 */
  maxRetries?: number;
  /** 重试间隔（毫秒），默认 1000 */
  retryDelay?: number;
  /** AbortSignal（外部取消） */
  signal?: AbortSignal;
}

// ============================================================
// 核心请求方法
// ============================================================

async function request<T>(
  path: string,
  options?: RequestInit,
  requestOptions?: RequestOptions,
): Promise<ApiResponse<T>> {
  const {
    timeout = DEFAULT_TIMEOUT,
    maxRetries = 0,
    retryDelay = 1000,
    signal: externalSignal,
  } = requestOptions ?? {};

  const controller = new AbortController();
  const { signal: internalSignal } = controller;

  // 合并外部 signal
  if (externalSignal) {
    if (externalSignal.aborted) {
      return { success: false, error: '请求已取消' };
    }
    externalSignal.addEventListener('abort', () => controller.abort(), { once: true });
  }

  // 超时定时器
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  let lastError: string = '';
  let attempts = 0;

  while (attempts <= maxRetries) {
    attempts++;
    try {
      const res = await fetch(`${API_BASE}${path}`, {
        ...options,
        signal: internalSignal,
      });

      if (!res.ok) {
        const errorBody = await res.text().catch(() => '');
        const errorCode = errorCodeFromStatus(res.status);

        // 可重试的状态码
        if (isRetryableStatus(res.status) && attempts <= maxRetries) {
          lastError = `[${errorCode}] HTTP ${res.status}: ${errorBody}`;
          await new Promise((r) => setTimeout(r, retryDelay * attempts));
          continue;
        }

        return {
          success: false,
          error: `[${errorCode}] HTTP ${res.status}: ${errorBody.slice(0, 200)}`,
        };
      }

      const data: ApiResponse<T> = await res.json();
      return data;
    } catch (err) {
      if (internalSignal.aborted) {
        if (externalSignal?.aborted) {
          return { success: false, error: '请求已取消' };
        }
        return { success: false, error: `[${ErrorCode.TIMEOUT}] 请求超时` };
      }

      const msg = err instanceof Error ? err.message : '网络请求失败';
      lastError = `[${ErrorCode.NETWORK_ERROR}] ${msg}`;

      if (attempts <= maxRetries) {
        await new Promise((r) => setTimeout(r, retryDelay * attempts));
        continue;
      }
    } finally {
      clearTimeout(timeoutId);
    }
  }

  return { success: false, error: lastError };
}

// ============================================================
// 快捷方法
// ============================================================

/** GET 请求 */
export async function get<T>(
  path: string,
  requestOptions?: RequestOptions,
): Promise<ApiResponse<T>> {
  return request<T>(path, undefined, requestOptions);
}

/** POST 请求 */
export async function post<T>(
  path: string,
  body?: unknown,
  requestOptions?: RequestOptions,
): Promise<ApiResponse<T>> {
  return request<T>(
    path,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    },
    requestOptions,
  );
}

/** PUT 请求 */
export async function put<T>(
  path: string,
  body?: unknown,
  requestOptions?: RequestOptions,
): Promise<ApiResponse<T>> {
  return request<T>(
    path,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    },
    requestOptions,
  );
}

/** PATCH 请求 */
export async function patch<T>(
  path: string,
  body?: unknown,
  requestOptions?: RequestOptions,
): Promise<ApiResponse<T>> {
  return request<T>(
    path,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    },
    requestOptions,
  );
}

/** DELETE 请求 */
export async function del<T>(
  path: string,
  requestOptions?: RequestOptions,
): Promise<ApiResponse<T>> {
  return request<T>(path, { method: 'DELETE' }, requestOptions);
}

// ============================================================
// SSE 流式请求（用于 AI 对话等场景）
// ============================================================

export interface SSEOptions {
  /** 消息回调 */
  onMessage: (data: string) => void;
  /** 错误回调 */
  onError?: (error: string) => void;
  /** 完成回调 */
  onDone?: () => void;
  /** AbortSignal */
  signal?: AbortSignal;
}

export async function ssePost(
  path: string,
  body: unknown,
  options: SSEOptions,
): Promise<void> {
  const { onMessage, onError, onDone, signal } = options;

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
      },
      body: JSON.stringify(body),
      signal,
    });

    if (!res.ok) {
      const errText = await res.text().catch(() => '');
      onError?.(`HTTP ${res.status}: ${errText}`);
      return;
    }

    const reader = res.body?.getReader();
    if (!reader) {
      onError?.('Response body is null');
      return;
    }

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // 解析 SSE 事件
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') {
            onDone?.();
            return;
          }
          onMessage(data);
        }
      }
    }

    onDone?.();
  } catch (err) {
    if (signal?.aborted) return;
    onError?.(err instanceof Error ? err.message : 'SSE 连接失败');
  }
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
