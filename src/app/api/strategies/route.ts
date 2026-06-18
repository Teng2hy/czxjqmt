import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';
import { strategyTemplates } from '@/lib/strategy/templates';

// GET /api/strategies - 获取策略列表
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const status = searchParams.get('status');
    const type = searchParams.get('type');

    const db = getDb();
    let query = db.from('strategies').select('*, accounts(name)', { count: 'exact' }).order('created_at', { ascending: false });

    if (status) query = query.eq('status', status);
    if (type) query = query.eq('type', type);

    const { data, error: dbError, count } = await query;
    if (dbError) throw new Error(dbError.message);
    return success({ data, total: count });
  } catch (e) {
    return error(`获取策略列表失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// POST /api/strategies - 创建策略
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { name, description, type, params_json, code, account_id } = body;

    if (!name || !type) {
      return error('策略名称和类型不能为空');
    }

    // 应用模板默认参数
    const template = strategyTemplates[type as keyof typeof strategyTemplates];
    const mergedParams = { ...(template?.defaultParams || {}), ...(params_json || {}) };

    const db = getDb();
    const { data, error: dbError } = await db.from('strategies').insert({
      name,
      description,
      type,
      version: 1,
      params_json: mergedParams,
      code: code || null,
      is_active: false,
      status: 'draft',
      account_id: account_id || null,
    }).select();

    if (dbError) throw new Error(dbError.message);

    // 创建初始版本记录
    if (data?.[0]) {
      await db.from('strategy_versions').insert({
        strategy_id: data[0].id,
        version: 1,
        params_json: mergedParams,
        code: code || null,
        change_note: '初始版本',
      });
    }

    return success(data?.[0], 201);
  } catch (e) {
    return error(`创建策略失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}
