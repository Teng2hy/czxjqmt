import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';

// GET /api/risk/events - 获取风控事件
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const severity = searchParams.get('severity');
    const level = searchParams.get('level');
    const page = Number(searchParams.get('page') || 1);
    const pageSize = Number(searchParams.get('pageSize') || 20);

    const db = getDb();
    let query = db.from('risk_events').select('*', { count: 'exact' })
      .order('created_at', { ascending: false });

    if (severity) query = query.eq('severity', severity);
    if (level) query = query.eq('level', level);

    const from = (page - 1) * pageSize;
    const to = from + pageSize - 1;
    query = query.range(from, to);

    const { data, error: dbError, count } = await query;
    if (dbError) throw new Error(dbError.message);

    return success({ data, total: count, page, pageSize });
  } catch (e) {
    return error(`获取风控事件失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}
