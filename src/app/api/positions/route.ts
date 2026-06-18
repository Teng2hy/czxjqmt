import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';

// GET /api/positions - 获取持仓列表
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const is_paper = searchParams.get('is_paper');

    const db = getDb();
    let query = db.from('positions').select('*, strategies(name), accounts(name, exchanges(slug))')
      .order('opened_at', { ascending: false });

    if (is_paper !== null) query = query.eq('is_paper', is_paper === 'true');

    const { data, error: dbError } = await query;
    if (dbError) throw new Error(dbError.message);

    return success(data);
  } catch (e) {
    return error(`获取持仓列表失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}
