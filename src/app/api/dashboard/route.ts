import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error, paginated } from '@/lib/api-utils';

// GET /api/dashboard - 获取Dashboard统计数据
export async function GET() {
  try {
    const db = getDb();

    const [strategies, positions, orders, riskEvents] = await Promise.all([
      db.from('strategies').select('id, status', { count: 'exact', head: false }).eq('is_active', true),
      db.from('positions').select('id, unrealized_pnl, is_paper', { count: 'exact', head: false }).eq('is_paper', false),
      db.from('orders').select('id, created_at', { count: 'exact', head: false })
        .gte('created_at', new Date(new Date().setHours(0, 0, 0, 0)).toISOString()),
      db.from('risk_events').select('id, severity', { count: 'exact', head: false })
        .gte('created_at', new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString()),
    ]);

    if (strategies.error) throw new Error(strategies.error.message);
    if (positions.error) throw new Error(positions.error.message);
    if (orders.error) throw new Error(orders.error.message);
    if (riskEvents.error) throw new Error(riskEvents.error.message);

    const activeStrategies = (strategies.data || []).filter((s: Record<string, unknown>) => s.status === 'running').length;
    const openPositions = (positions.data || []).length;
    const totalPnl = (positions.data || []).reduce(
      (sum: number, p: Record<string, unknown>) => sum + Number(p.unrealized_pnl || 0), 0
    );
    const todayOrders = orders.data?.length || 0;
    const riskAlerts = (riskEvents.data || []).filter(
      (e: Record<string, unknown>) => e.severity === 'critical' || e.severity === 'warning'
    ).length;

    // 模拟盘盈亏
    const paperPositions = await db.from('positions').select('unrealized_pnl')
      .eq('is_paper', true);
    const paperPnl = (paperPositions.data || []).reduce(
      (sum: number, p: Record<string, unknown>) => sum + Number(p.unrealized_pnl || 0), 0
    );

    return success({
      activeStrategies,
      openPositions,
      totalPnl: Math.round(totalPnl * 100) / 100,
      todayOrders,
      riskAlerts,
      paperPnl: Math.round(paperPnl * 100) / 100,
    });
  } catch (e) {
    return error(`获取仪表盘数据失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}
