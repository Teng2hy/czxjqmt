import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';
import { submitPaperOrder, getPaperPositions, getPaperOrders, getPaperBalance } from '@/lib/paper';

// GET /api/paper - 获取模拟盘数据
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const account_id = searchParams.get('account_id') || 'default';

    const positions = getPaperPositions(account_id);
    const orders = getPaperOrders(account_id);
    const balance = getPaperBalance(account_id);

    return success({ positions, orders, balance });
  } catch (e) {
    return error(`获取模拟盘数据失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// POST /api/paper - 提交模拟订单
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { account_id, strategy_id, symbol, side, order_type, quantity, price } = body;

    if (!symbol || !side || !order_type || !quantity) {
      return error('缺少必要参数');
    }

    // 使用模拟价格（实际应从行情获取）
    const currentPrice = price || (30000 + Math.random() * 10000);

    const order = submitPaperOrder(
      account_id || 'default',
      { strategy_id: strategy_id || 'manual', symbol, side, order_type, quantity, price: currentPrice },
      currentPrice
    );

    // 同步写入数据库
    const db = getDb();
    await db.from('orders').insert({
      ...order,
      account_id: account_id || 'default',
    });

    return success(order, 201);
  } catch (e) {
    return error(`提交模拟订单失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}
