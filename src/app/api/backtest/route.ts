import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';
import type { Kline as KlineType, Timeframe } from '@/types';
import { runBacktest } from '@/lib/backtest';

// GET /api/backtest - 获取回测结果列表
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const strategy_id = searchParams.get('strategy_id');

    const db = getDb();
    let query = db.from('backtest_results').select('*, strategies(name)').order('created_at', { ascending: false });
    if (strategy_id) query = query.eq('strategy_id', strategy_id);

    const { data, error: dbError } = await query;
    if (dbError) throw new Error(dbError.message);
    return success(data);
  } catch (e) {
    return error(`获取回测结果失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// POST /api/backtest - 执行回测
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { strategy_id, symbol, timeframe, start_date, end_date, initial_capital, params } = body;

    if (!strategy_id || !symbol || !timeframe || !start_date || !end_date || !initial_capital) {
      return error('缺少必要参数');
    }

    const db = getDb();

    // 创建回测记录
    const { data: result, error: dbError } = await db.from('backtest_results').insert({
      strategy_id,
      symbol,
      timeframe,
      start_date,
      end_date,
      initial_capital: String(initial_capital),
      final_capital: String(initial_capital),
      status: 'running',
      params_json: params || null,
    }).select();

    if (dbError) throw new Error(dbError.message);

    // 获取K线数据
    const { data: klines } = await db.from('klines')
      .select('*')
      .eq('symbol', symbol)
      .eq('timeframe', timeframe)
      .gte('open_time', start_date)
      .lte('open_time', end_date)
      .order('open_time', { ascending: true });

    if (!klines || klines.length === 0) {
      // 无K线数据时使用模拟数据
      const mockKlines = generateMockKlines(symbol, timeframe, start_date, end_date) as KlineType[];
      const btResult = runBacktest(mockKlines, body);

      await db.from('backtest_results').update({
        final_capital: String(btResult.finalCapital),
        total_return: String(btResult.totalReturn),
        max_drawdown: String(btResult.maxDrawdown),
        win_rate: String(btResult.winRate),
        profit_factor: String(btResult.profitFactor),
        sharpe_ratio: String(btResult.sharpeRatio),
        total_trades: btResult.totalTrades,
        equity_curve_json: btResult.equityCurve,
        status: 'completed',
      }).eq('id', result?.[0]?.id);

      return success({ ...result?.[0], ...btResult, status: 'completed' });
    }

    // 执行回测
    const btResult = runBacktest(klines as KlineType[], body);

    await db.from('backtest_results').update({
      final_capital: String(btResult.finalCapital),
      total_return: String(btResult.totalReturn),
      max_drawdown: String(btResult.maxDrawdown),
      win_rate: String(btResult.winRate),
      profit_factor: String(btResult.profitFactor),
      sharpe_ratio: String(btResult.sharpeRatio),
      total_trades: btResult.totalTrades,
      equity_curve_json: btResult.equityCurve,
      trades_json: btResult.trades,
      status: 'completed',
    }).eq('id', result?.[0]?.id);

    return success({ ...result?.[0], ...btResult, status: 'completed' });
  } catch (e) {
    return error(`执行回测失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}

// 生成模拟K线数据（用于演示）
function generateMockKlines(symbol: string, timeframe: string, startDate: string, endDate: string) {
  const klines: KlineType[] = [];
  const start = new Date(startDate).getTime();
  const end = new Date(endDate).getTime();
  const interval = timeframe === '1d' ? 86400000 : timeframe === '1h' ? 3600000 : 300000;
  let price = 40000 + Math.random() * 10000;

  for (let t = start; t <= end; t += interval) {
    const change = (Math.random() - 0.48) * price * 0.02;
    const open = price;
    const close = price + change;
    const high = Math.max(open, close) * (1 + Math.random() * 0.01);
    const low = Math.min(open, close) * (1 - Math.random() * 0.01);
    const volume = 100 + Math.random() * 1000;

    klines.push({
      id: klines.length,
      exchange_slug: 'gate',
      symbol,
      timeframe: timeframe as Timeframe,
      open_time: new Date(t).toISOString(),
      open: String(open.toFixed(2)),
      high: String(high.toFixed(2)),
      low: String(low.toFixed(2)),
      close: String(close.toFixed(2)),
      volume: String(volume.toFixed(2)),
    });

    price = close;
  }

  return klines;
}
