/**
 * 交易所统一接口抽象层
 * 策略层不关心交易所差异，通过统一接口与交易所交互
 */

export interface IExchangeAdapter {
  readonly slug: string;
  readonly name: string;

  // 行情
  fetchTicker(symbol: string): Promise<import('@/types').Ticker>;
  fetchKlines(symbol: string, timeframe: string, since?: number, limit?: number): Promise<import('@/types').Kline[]>;
  fetchOrderBook(symbol: string, limit?: number): Promise<{ bids: [number, number][]; asks: [number, number][] }>;

  // 账户
  fetchBalance(): Promise<Record<string, { free: number; used: number; total: number }>>;
  fetchPositions(symbols?: string[]): Promise<import('@/types').Position[]>;

  // 交易
  createOrder(params: CreateOrderParams): Promise<ExchangeOrderResult>;
  cancelOrder(orderId: string, symbol: string): Promise<void>;
  fetchOrder(orderId: string, symbol: string): Promise<ExchangeOrderResult>;
  fetchOrders(symbol: string, since?: number, limit?: number): Promise<ExchangeOrderResult[]>;

  // 合约特有
  setLeverage(symbol: string, leverage: number): Promise<void>;
  setMarginMode(symbol: string, mode: 'cross' | 'isolated'): Promise<void>;
}

export interface CreateOrderParams {
  symbol: string;
  side: 'buy' | 'sell';
  type: 'market' | 'limit';
  amount: number;
  price?: number;
  params?: Record<string, unknown>;
}

export interface ExchangeOrderResult {
  id: string;
  symbol: string;
  side: 'buy' | 'sell';
  type: string;
  amount: number;
  price: number;
  average?: number;
  filled?: number;
  remaining?: number;
  cost?: number;
  fee?: { cost: number; currency: string };
  status: string;
  timestamp: number;
}
