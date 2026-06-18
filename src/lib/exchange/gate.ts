/**
 * Gate 交易所适配器 (基于 ccxt)
 * 支持现货和USDT永续合约
 */

import type { IExchangeAdapter, CreateOrderParams, ExchangeOrderResult } from './base';
import type { Ticker, Kline, Position } from '@/types';

export class GateAdapter implements IExchangeAdapter {
  readonly slug = 'gate';
  readonly name = 'Gate.io';
  private config: {
    apiKey: string;
    secret: string;
    mode: 'testnet' | 'live';
  };

  constructor(config: { apiKey: string; secret: string; mode: 'testnet' | 'live' }) {
    this.config = config;
  }

  /**
   * 创建 ccxt 交易所实例
   * 生产环境中实际创建 ccxt exchange 对象
   */
  private createExchange() {
    // 动态导入 ccxt，避免构建时问题
    const ccxt = require('ccxt');
    const exchange = new ccxt.gateio({
      apiKey: this.config.apiKey,
      secret: this.config.secret,
      sandbox: this.config.mode === 'testnet',
      options: { defaultType: 'swap' },
    });
    return exchange;
  }

  async fetchTicker(symbol: string): Promise<Ticker> {
    const exchange = this.createExchange();
    const ticker = await exchange.fetchTicker(symbol);
    return {
      symbol: ticker.symbol,
      last: ticker.last ?? 0,
      bid: ticker.bid ?? 0,
      ask: ticker.ask ?? 0,
      high24h: ticker.high ?? 0,
      low24h: ticker.low ?? 0,
      volume24h: ticker.baseVolume ?? 0,
      change24h: ticker.percentage ?? 0,
    };
  }

  async fetchKlines(symbol: string, timeframe: string, since?: number, limit?: number): Promise<Kline[]> {
    const exchange = this.createExchange();
    const ohlcv = await exchange.fetchOHLCV(symbol, timeframe, since, limit);
    return ohlcv.map((c: number[]) => ({
      id: 0,
      exchange_slug: this.slug,
      symbol,
      timeframe: timeframe as Kline['timeframe'],
      open_time: new Date(c[0]).toISOString(),
      open: String(c[1]),
      high: String(c[2]),
      low: String(c[3]),
      close: String(c[4]),
      volume: String(c[5]),
    }));
  }

  async fetchOrderBook(symbol: string, limit?: number): Promise<{ bids: [number, number][]; asks: [number, number][] }> {
    const exchange = this.createExchange();
    const ob = await exchange.fetchOrderBook(symbol, limit);
    return { bids: ob.bids as [number, number][], asks: ob.asks as [number, number][] };
  }

  async fetchBalance(): Promise<Record<string, { free: number; used: number; total: number }>> {
    const exchange = this.createExchange();
    const balance = await exchange.fetchBalance();
    const result: Record<string, { free: number; used: number; total: number }> = {};
    for (const [currency, data] of Object.entries(balance)) {
      if (currency === 'info' || currency === 'free' || currency === 'used' || currency === 'total') continue;
      const d = data as { free?: number; used?: number; total?: number };
      if (d.total && d.total > 0) {
        result[currency] = { free: d.free ?? 0, used: d.used ?? 0, total: d.total ?? 0 };
      }
    }
    return result;
  }

  async fetchPositions(symbols?: string[]): Promise<Position[]> {
    const exchange = this.createExchange();
    const positions = await exchange.fetchPositions(symbols);
    return positions.map((p: Record<string, unknown>) => ({
      id: '',
      account_id: '',
      strategy_id: null,
      symbol: (p.symbol as string) ?? '',
      side: (p.side as 'long' | 'short') ?? 'long',
      quantity: String(p.contracts ?? 0),
      entry_price: String(p.entryPrice ?? 0),
      mark_price: String(p.markPrice ?? 0),
      unrealized_pnl: String(p.unrealizedPnl ?? 0),
      leverage: Number(p.leverage ?? 1),
      is_paper: false,
      opened_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    }));
  }

  async createOrder(params: CreateOrderParams): Promise<ExchangeOrderResult> {
    const exchange = this.createExchange();
    const order = await exchange.createOrder(
      params.symbol,
      params.type,
      params.side,
      params.amount,
      params.price,
      params.params
    );
    return {
      id: order.id,
      symbol: order.symbol,
      side: order.side as 'buy' | 'sell',
      type: order.type,
      amount: order.amount,
      price: order.price ?? 0,
      average: order.average,
      filled: order.filled,
      remaining: order.remaining,
      cost: order.cost,
      fee: order.fee ? { cost: order.fee.cost, currency: order.fee.currency } : undefined,
      status: order.status,
      timestamp: order.timestamp ?? Date.now(),
    };
  }

  async cancelOrder(orderId: string, symbol: string): Promise<void> {
    const exchange = this.createExchange();
    await exchange.cancelOrder(orderId, symbol);
  }

  async fetchOrder(orderId: string, symbol: string): Promise<ExchangeOrderResult> {
    const exchange = this.createExchange();
    const order = await exchange.fetchOrder(orderId, symbol);
    return {
      id: order.id,
      symbol: order.symbol,
      side: order.side as 'buy' | 'sell',
      type: order.type,
      amount: order.amount,
      price: order.price ?? 0,
      average: order.average,
      filled: order.filled,
      remaining: order.remaining,
      cost: order.cost,
      fee: order.fee ? { cost: order.fee.cost, currency: order.fee.currency } : undefined,
      status: order.status,
      timestamp: order.timestamp ?? Date.now(),
    };
  }

  async fetchOrders(symbol: string, since?: number, limit?: number): Promise<ExchangeOrderResult[]> {
    const exchange = this.createExchange();
    const orders = await exchange.fetchOrders(symbol, since, limit);
    return orders.map((o: Record<string, unknown>) => ({
      id: o.id as string,
      symbol: o.symbol as string,
      side: o.side as 'buy' | 'sell',
      type: o.type as string,
      amount: o.amount as number,
      price: (o.price as number) ?? 0,
      average: o.average as number | undefined,
      filled: o.filled as number | undefined,
      remaining: o.remaining as number | undefined,
      cost: o.cost as number | undefined,
      fee: o.fee ? { cost: (o.fee as Record<string, number>).cost, currency: (o.fee as Record<string, string>).currency } : undefined,
      status: o.status as string,
      timestamp: (o.timestamp as number) ?? Date.now(),
    }));
  }

  async setLeverage(symbol: string, leverage: number): Promise<void> {
    const exchange = this.createExchange();
    await exchange.setLeverage(leverage, symbol);
  }

  async setMarginMode(symbol: string, mode: 'cross' | 'isolated'): Promise<void> {
    const exchange = this.createExchange();
    await exchange.setMarginMode(mode, symbol);
  }
}

/**
 * 交易所适配器工厂
 */
export function createExchangeAdapter(
  slug: string,
  config: { apiKey: string; secret: string; mode: 'testnet' | 'live' }
): IExchangeAdapter {
  switch (slug) {
    case 'gate':
      return new GateAdapter(config);
    default:
      throw new Error(`不支持的交易所: ${slug}`);
  }
}
