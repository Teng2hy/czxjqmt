import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';

// GET /api/exchanges - 获取交易所列表
export async function GET() {
  try {
    const db = getDb();
    const { data, error: dbError } = await db.from('exchanges').select('*').order('created_at', { ascending: true });
    if (dbError) throw new Error(dbError.message);
    return success(data);
  } catch (e) {
    return error(`获取交易所列表失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// POST /api/exchanges - 添加交易所
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { name, slug, config } = body;

    if (!name || !slug) {
      return error('名称和标识不能为空');
    }

    const db = getDb();
    const { data, error: dbError } = await db.from('exchanges').insert({
      name,
      slug,
      config: config || {},
      is_active: true,
    }).select();

    if (dbError) throw new Error(dbError.message);
    return success(data?.[0], 201);
  } catch (e) {
    return error(`添加交易所失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}
