import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';

// GET /api/strategies/[id] - 获取策略详情（含版本历史）
export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const db = getDb();

    const { data: strategy, error: dbError } = await db.from('strategies')
      .select('*, accounts(name), strategy_versions(*)')
      .eq('id', id)
      .maybeSingle();

    if (dbError) throw new Error(dbError.message);
    if (!strategy) return error('策略不存在', 404);

    return success(strategy);
  } catch (e) {
    return error(`获取策略详情失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// PATCH /api/strategies/[id] - 更新策略
export async function PATCH(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const body = await request.json();
    const db = getDb();

    // 获取当前版本号
    const { data: current } = await db.from('strategies').select('version, status').eq('id', id).maybeSingle();
    if (!current) return error('策略不存在', 404);

    const updateData: Record<string, unknown> = { updated_at: new Date().toISOString() };

    // 状态变更
    if (body.status) {
      const validStatuses = ['draft', 'running', 'paused', 'stopped', 'error'];
      if (!validStatuses.includes(body.status)) return error('无效的状态值');
      updateData.status = body.status;
      updateData.is_active = body.status === 'running';
    }

    // 参数/代码变更 → 创建新版本
    if (body.params_json || body.code) {
      const newVersion = (current.version || 0) + 1;
      updateData.version = newVersion;
      if (body.params_json) updateData.params_json = body.params_json;
      if (body.code) updateData.code = body.code;

      await db.from('strategy_versions').insert({
        strategy_id: id,
        version: newVersion,
        params_json: body.params_json || null,
        code: body.code || null,
        change_note: body.change_note || `版本 ${newVersion}`,
      });
    }

    const { data, error: dbError } = await db.from('strategies').update(updateData).eq('id', id).select();
    if (dbError) throw new Error(dbError.message);

    return success(data?.[0]);
  } catch (e) {
    return error(`更新策略失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}

// DELETE /api/strategies/[id] - 删除策略
export async function DELETE(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const db = getDb();

    const { data: strategy } = await db.from('strategies').select('status').eq('id', id).maybeSingle();
    if (!strategy) return error('策略不存在', 404);
    if (strategy.status === 'running') return error('运行中的策略不能删除，请先停止');

    await db.from('strategy_versions').delete().eq('strategy_id', id);
    await db.from('strategies').delete().eq('id', id);

    return success({ deleted: true });
  } catch (e) {
    return error(`删除策略失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}
