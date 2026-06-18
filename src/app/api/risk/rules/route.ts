import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';

// GET /api/risk/rules - 获取风控规则
export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const level = searchParams.get('level');

    const db = getDb();
    let query = db.from('risk_rules').select('*').order('created_at', { ascending: false });
    if (level) query = query.eq('level', level);

    const { data, error: dbError } = await query;
    if (dbError) throw new Error(dbError.message);
    return success(data);
  } catch (e) {
    return error(`获取风控规则失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// POST /api/risk/rules - 创建风控规则
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { level, target_id, rule_type, threshold, action } = body;

    if (!level || !rule_type || threshold === undefined) {
      return error('层级、规则类型和阈值不能为空');
    }

    const db = getDb();
    const { data, error: dbError } = await db.from('risk_rules').insert({
      level,
      target_id: target_id || null,
      rule_type,
      threshold: String(threshold),
      action: action || 'reject',
      is_active: true,
    }).select();

    if (dbError) throw new Error(dbError.message);
    return success(data?.[0], 201);
  } catch (e) {
    return error(`创建风控规则失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}
