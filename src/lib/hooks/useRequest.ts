/**
 * 通用数据请求 Hook — 统一 loading/error/data 管理
 *
 * 替代各页面中重复的 useState + useEffect + fetch 模式
 */
'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { get, post } from '@/lib/api-client';
import type { ApiResponse } from '@/types';

interface UseRequestOptions<T> {
  /** 请求路径 */
  path: string;
  /** 请求方法 */
  method?: 'GET' | 'POST';
  /** POST 请求体 */
  body?: unknown;
  /** 是否自动发起请求（默认 true） */
  autoFetch?: boolean;
  /** 数据转换函数 */
  transform?: (data: T) => T;
  /** 请求成功回调 */
  onSuccess?: (data: T) => void;
  /** 请求失败回调 */
  onError?: (error: string) => void;
}

interface UseRequestResult<T> {
  /** 响应数据 */
  data: T | null;
  /** 加载状态 */
  loading: boolean;
  /** 错误信息 */
  error: string | null;
  /** 手动刷新 */
  refresh: () => Promise<void>;
  /** 手动发起请求（可覆盖参数） */
  fetch: (overrides?: Partial<UseRequestOptions<T>>) => Promise<T | null>;
}

export function useRequest<T>(options: UseRequestOptions<T>): UseRequestResult<T> {
  const {
    path,
    method = 'GET',
    body,
    autoFetch = true,
    transform,
    onSuccess,
    onError,
  } = options;

  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(autoFetch);
  const [error, setError] = useState<string | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const fetch = useCallback(async (overrides?: Partial<UseRequestOptions<T>>): Promise<T | null> => {
    const fetchPath = overrides?.path ?? path;
    const fetchMethod = overrides?.method ?? method;
    const fetchBody = overrides?.body ?? body;

    if (!mountedRef.current) return null;

    setLoading(true);
    setError(null);

    try {
      const result: ApiResponse<T> = fetchMethod === 'POST'
        ? await post<T>(fetchPath, fetchBody)
        : await get<T>(fetchPath);

      if (!mountedRef.current) return null;

      if (result.success && result.data !== undefined) {
        const transformed = transform ? transform(result.data) : result.data;
        setData(transformed);
        onSuccess?.(transformed);
        return transformed;
      } else {
        const errMsg = result.error || '请求失败';
        setError(errMsg);
        onError?.(errMsg);
        return null;
      }
    } catch (err) {
      if (!mountedRef.current) return null;
      const errMsg = err instanceof Error ? err.message : '网络请求失败';
      setError(errMsg);
      onError?.(errMsg);
      return null;
    } finally {
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, [path, method, body, transform, onSuccess, onError]);

  const refresh = useCallback(async () => {
    await fetch();
  }, [fetch]);

  useEffect(() => {
    if (autoFetch) {
      fetch();
    }
  }, [autoFetch, fetch]);

  return { data, loading, error, refresh, fetch };
}

/**
 * 轮询请求 Hook — 用于实时数据场景
 */
interface UsePollingOptions<T> extends Omit<UseRequestOptions<T>, 'autoFetch'> {
  /** 轮询间隔（毫秒），0 表示不轮询 */
  interval?: number;
  /** 页面不可见时是否暂停 */
  pauseOnHidden?: boolean;
}

export function usePolling<T>(options: UsePollingOptions<T>): UseRequestResult<T> {
  const { interval = 0, pauseOnHidden = true, ...requestOptions } = options;
  const result = useRequest<T>({ ...requestOptions, autoFetch: true });
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (interval <= 0) return;

    const startPolling = () => {
      intervalRef.current = setInterval(() => {
        result.refresh();
      }, interval);
    };

    const stopPolling = () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };

    startPolling();

    if (pauseOnHidden) {
      const handleVisibility = () => {
        if (document.hidden) {
          stopPolling();
        } else {
          result.refresh();
          startPolling();
        }
      };
      document.addEventListener('visibilitychange', handleVisibility);
      return () => {
        stopPolling();
        document.removeEventListener('visibilitychange', handleVisibility);
      };
    }

    return stopPolling;
  }, [interval, pauseOnHidden, result]);

  return result;
}

/**
 * 分页请求 Hook — 用于表格/列表分页场景
 */
interface UsePaginatedOptions<T> extends Omit<UseRequestOptions<T>, 'autoFetch'> {
  /** 默认页码 */
  defaultPage?: number;
  /** 默认每页数量 */
  defaultPageSize?: number;
}

interface UsePaginatedResult<T> {
  data: T[];
  total: number;
  page: number;
  pageSize: number;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  setPage: (page: number) => void;
  setPageSize: (size: number) => void;
}

export function usePaginated<T>(
  options: UsePaginatedOptions<PaginatedData<T>>
): UsePaginatedResult<T> {
  const { defaultPage = 1, defaultPageSize = 20, path, method = 'GET', body } = options;

  const [page, setPage] = useState(defaultPage);
  const [pageSize, setPageSize] = useState(defaultPageSize);
  const [items, setItems] = useState<T[]>([]);
  const [total, setTotal] = useState(0);

  const fetchPath = `${path}${path.includes('?') ? '&' : '?'}page=${page}&page_size=${pageSize}`;

  const result = useRequest<PaginatedData<T>>({
    path: fetchPath,
    method,
    body,
    transform: (data) => data,
    onSuccess: (data) => {
      setItems(data.items);
      setTotal(data.total);
    },
  });

  const handleSetPage = useCallback((p: number) => {
    setPage(p);
  }, []);

  const handleSetPageSize = useCallback((s: number) => {
    setPageSize(s);
    setPage(1);
  }, []);

  return {
    data: items,
    total,
    page,
    pageSize,
    loading: result.loading,
    error: result.error,
    refresh: result.refresh,
    setPage: handleSetPage,
    setPageSize: handleSetPageSize,
  };
}

/** 分页数据泛型 */
interface PaginatedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
