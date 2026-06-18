/**
 * 回测引擎
 * 基于历史K线数据模拟策略执行
 */

import type { Kline, BacktestResult, Strategy, BacktestRequest } from '@/types';

export interface BacktestTrade {
  entryTime: string;
  exitTime: string;
  side: 'buy' | 'sell';
  entryPrice: number;
  exitPrice: number;
  quantity: number;
  pnl: number;
  pnlPercent: number;
}

export interface BacktestEngineResult {
  trades: BacktestTrade[];
  equityCurve: { time: string; equity: number }[];
  totalReturn: number;
  maxDrawdown: number;
  winRate: number;
  profitFactor: number;
  sharpeRatio: number;
  totalTrades: number;
  finalCapital: number;
}

/**
 * 简单均线交叉策略回测示例
 * 实际生产中应加载策略代码执行
 */
function defaultStrategy(
  klines: Kline[],
  params: Record<string, unknown>
): { signals: { index: number; side: 'buy' | 'sell' }[] } {
  const shortPeriod = Number(params.shortPeriod) || 5;
  const longPeriod = Number(params.longPeriod) || 20;

  const closes = klines.map((k) => Number(k.close));
  const signals: { index: number; side: 'buy' | 'sell' }[] = [];

  for (let i = longPeriod; i < closes.length; i++) {
    const shortMA = closes.slice(i - shortPeriod, i).reduce((a, b) => a + b, 0) / shortPeriod;
    const longMA = closes.slice(i - longPeriod, i).reduce((a, b) => a + b, 0) / longPeriod;
    const prevShortMA = closes.slice(i - shortPeriod - 1, i - 1).reduce((a, b) => a + b, 0) / shortPeriod;
    const prevLongMA = closes.slice(i - longPeriod - 1, i - 1).reduce((a, b) => a + b, 0) / longPeriod;

    if (prevShortMA <= prevLongMA && shortMA > longMA) {
      signals.push({ index: i, side: 'buy' });
    } else if (prevShortMA >= prevLongMA && shortMA < longMA) {
      signals.push({ index: i, side: 'sell' });
    }
  }

  return { signals };
}

/**
 * 执行回测
 */
export function runBacktest(
  klines: Kline[],
  request: BacktestRequest
): BacktestEngineResult {
  const params = request.params || { shortPeriod: 5, longPeriod: 20 };
  const { signals } = defaultStrategy(klines, params);

  let capital = request.initial_capital;
  let position: { side: 'buy' | 'sell'; price: number; quantity: number; entryTime: string } | null = null;
  const trades: BacktestTrade[] = [];
  const equityCurve: { time: string; equity: number }[] = [];

  let peak = capital;
  let maxDrawdown = 0;

  for (const signal of signals) {
    const kline = klines[signal.index];
    if (!kline) continue;

    const price = Number(kline.close);

    if (signal.side === 'buy' && !position) {
      const quantity = (capital * 0.95) / price; // 95% 仓位
      position = { side: 'buy', price, quantity, entryTime: kline.open_time };
    } else if (signal.side === 'sell' && position) {
      const pnl = (price - position.price) * position.quantity;
      capital += pnl;
      trades.push({
        entryTime: position.entryTime,
        exitTime: kline.open_time,
        side: position.side,
        entryPrice: position.price,
        exitPrice: price,
        quantity: position.quantity,
        pnl,
        pnlPercent: ((price - position.price) / position.price) * 100,
      });
      position = null;
    }

    // 更新权益曲线和最大回撤
    const equity = position ? capital + (price - position.price) * position.quantity : capital;
    equityCurve.push({ time: kline.open_time, equity: Math.round(equity * 100) / 100 });
    peak = Math.max(peak, equity);
    const drawdown = (peak - equity) / peak;
    maxDrawdown = Math.max(maxDrawdown, drawdown);
  }

  // 计算统计指标
  const winningTrades = trades.filter((t) => t.pnl > 0);
  const losingTrades = trades.filter((t) => t.pnl < 0);
  const totalReturn = (capital - request.initial_capital) / request.initial_capital;
  const winRate = trades.length > 0 ? winningTrades.length / trades.length : 0;
  const grossProfit = winningTrades.reduce((s, t) => s + t.pnl, 0);
  const grossLoss = Math.abs(losingTrades.reduce((s, t) => s + t.pnl, 0));
  const profitFactor = grossLoss > 0 ? grossProfit / grossLoss : grossProfit > 0 ? Infinity : 0;

  // 简化 Sharpe Ratio (假设无风险利率为0)
  const returns = trades.map((t) => t.pnlPercent / 100);
  const avgReturn = returns.length > 0 ? returns.reduce((a, b) => a + b, 0) / returns.length : 0;
  const stdReturn = returns.length > 1
    ? Math.sqrt(returns.reduce((s, r) => s + (r - avgReturn) ** 2, 0) / (returns.length - 1))
    : 1;
  const sharpeRatio = stdReturn > 0 ? avgReturn / stdReturn * Math.sqrt(252) : 0;

  return {
    trades,
    equityCurve,
    totalReturn,
    maxDrawdown,
    winRate,
    profitFactor,
    sharpeRatio,
    totalTrades: trades.length,
    finalCapital: capital,
  };
}
