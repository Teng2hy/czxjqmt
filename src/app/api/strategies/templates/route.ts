import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';
import { strategyTemplates } from '@/lib/strategy/templates';

// GET /api/strategies/templates/list - 获取策略模板
export async function GET() {
  try {
    return success(Object.values(strategyTemplates));
  } catch (e) {
    return error(`获取策略模板失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}
