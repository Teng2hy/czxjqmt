import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';
import type { Timeframe } from '@/types';

// GET /api/market/klines - 获取K线数据
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const symbol = searchParams.get('symbol') || 'BTC/USDT';
    const timeframe = (searchParams.get('timeframe') || '1h') as Timeframe;
    const exchange = searchParams.get('exchange') || 'gate';
    const limit = Math.min(Number(searchParams.get('limit') || 500), 1000);

    const db = getDb();
    const { data, error: dbError } = await db.from('klines')
      .select('*')
      .eq('exchange_slug', exchange)
      .eq('symbol', symbol)
      .eq('timeframe', timeframe)
      .order('open_time', { ascending: false })
      .limit(limit);

    if (dbError) throw new Error(dbError.message);
    return success(data?.reverse() || []);
  } catch (e) {
    return error(`获取行情数据失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}
