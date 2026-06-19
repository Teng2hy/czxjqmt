"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export interface TickerData {
  symbol: string;
  last: number;
  change: number;
  changePct: number;
  high: number;
  low: number;
  volume: number;
  timestamp: number;
}

interface UseWebSocketOptions {
  url?: string;
  onMessage?: (data: TickerData) => void;
  reconnectInterval?: number;
  maxReconnectAttempts?: number;
}

interface UseWebSocketReturn {
  tickers: Record<string, TickerData>;
  connected: boolean;
  subscribe: (symbols: string[]) => void;
  unsubscribe: (symbols: string[]) => void;
  connectionStatus: "connecting" | "connected" | "disconnected" | "reconnecting";
}

export function useMarketWebSocket(
  options: UseWebSocketOptions = {}
): UseWebSocketReturn {
  const {
    onMessage,
    reconnectInterval = 3000,
    maxReconnectAttempts = 10,
  } = options;

  const [tickers, setTickers] = useState<Record<string, TickerData>>({});
  const [connected, setConnected] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState<
    "connecting" | "connected" | "disconnected" | "reconnecting"
  >("disconnected");

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectCountRef = useRef(0);
  const reconnectTimerRef = useRef<NodeJS.Timeout | null>(null);
  const subscriptionsRef = useRef<string[]>([]);

  const connect = useCallback(() => {
    if (
      wsRef.current &&
      (wsRef.current.readyState === WebSocket.CONNECTING ||
        wsRef.current.readyState === WebSocket.OPEN)
    ) {
      return;
    }

    // Use SSE via the Next.js proxy instead of direct WebSocket
    // The backend WS service pushes ticker data via SSE endpoint
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/api/market/ws/ticker-stream`;

    setConnectionStatus("connecting");

    try {
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        setConnected(true);
        setConnectionStatus("connected");
        reconnectCountRef.current = 0;

        // Re-subscribe to previous symbols
        if (subscriptionsRef.current.length > 0) {
          ws.send(
            JSON.stringify({
              action: "subscribe",
              symbols: subscriptionsRef.current,
            })
          );
        }
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.symbol) {
            setTickers((prev) => ({
              ...prev,
              [data.symbol]: data,
            }));
            onMessage?.(data);
          }
        } catch {
          // Ignore non-JSON messages
        }
      };

      ws.onclose = () => {
        setConnected(false);
        setConnectionStatus("disconnected");
        wsRef.current = null;

        // Auto-reconnect with exponential backoff
        if (reconnectCountRef.current < maxReconnectAttempts) {
          setConnectionStatus("reconnecting");
          const delay =
            reconnectInterval *
            Math.pow(1.5, reconnectCountRef.current);
          reconnectTimerRef.current = setTimeout(() => {
            reconnectCountRef.current += 1;
            connect();
          }, Math.min(delay, 30000));
        }
      };

      ws.onerror = () => {
        ws.close();
      };

      wsRef.current = ws;
    } catch {
      setConnectionStatus("disconnected");
    }
  }, [onMessage, reconnectInterval, maxReconnectAttempts]);

  const subscribe = useCallback(
    (symbols: string[]) => {
      subscriptionsRef.current = [
        ...new Set([...subscriptionsRef.current, ...symbols]),
      ];

      if (
        wsRef.current &&
        wsRef.current.readyState === WebSocket.OPEN
      ) {
        wsRef.current.send(
          JSON.stringify({ action: "subscribe", symbols })
        );
      }
    },
    []
  );

  const unsubscribe = useCallback((symbols: string[]) => {
    subscriptionsRef.current = subscriptionsRef.current.filter(
      (s) => !symbols.includes(s)
    );

    if (
      wsRef.current &&
      wsRef.current.readyState === WebSocket.OPEN
    ) {
      wsRef.current.send(
        JSON.stringify({ action: "unsubscribe", symbols })
      );
    }
  }, []);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [connect]);

  return {
    tickers,
    connected,
    subscribe,
    unsubscribe,
    connectionStatus,
  };
}

/**
 * SSE-based ticker hook - uses Server-Sent Events as fallback
 * when WebSocket is not available (more reliable through proxies)
 */
export function useTickerSSE(
  symbols: string[] = ["BTC/USDT", "ETH/USDT"]
) {
  const [tickers, setTickers] = useState<Record<string, TickerData>>({});
  const [connected, setConnected] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    // Use SSE endpoint for real-time ticker updates
    const params = symbols.map((s) => `symbol=${encodeURIComponent(s)}`).join("&");
    const url = `/api/market/ticker-stream?${params}`;

    const es = new EventSource(url);
    eventSourceRef.current = es;

    es.onopen = () => setConnected(true);

    es.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.symbol) {
          setTickers((prev) => ({ ...prev, [data.symbol]: data }));
        }
      } catch {
        // Ignore
      }
    };

    es.onerror = () => {
      setConnected(false);
      es.close();
      // SSE will auto-reconnect
    };

    return () => {
      es.close();
      eventSourceRef.current = null;
    };
  }, [symbols.join(",")]);

  return { tickers, connected };
}
