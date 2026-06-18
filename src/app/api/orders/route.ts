import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';

// GET /api/orders - 获取订单列表
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const status = searchParams.get('status');
    const symbol = searchParams.get('symbol');
    const is_paper = searchParams.get('is_paper');
    const page = Number(searchParams.get('page') || 1);
    const pageSize = Number(searchParams.get('pageSize') || 20);

    const db = getDb();
    let query = db.from('orders').select('*, strategies(name), accounts(name)', { count: 'exact' })
      .order('created_at', { ascending: false });

    if (status) query = query.eq('status', status);
    if (symbol) query = query.eq('symbol', symbol);
    if (is_paper !== null) query = query.eq('is_paper', is_paper === 'true');

    const from = (page - 1) * pageSize;
    const to = from + pageSize - 1;
    query = query.range(from, to);

    const { data, error: dbError, count } = await query;
    if (dbError) throw new Error(dbError.message);

    return success({ data, total: count, page, pageSize });
  } catch (e) {
    return error(`获取订单列表失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}
