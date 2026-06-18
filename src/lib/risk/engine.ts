/**
 * 分层风控引擎
 * 五层风控: 账户级 → 交易所级 → 策略级 → 交易对级 → 订单级
 * 所有交易必须经过风控
 */

import type { OrderIntent, RiskRule, RiskEvent, RiskLevel, RiskSeverity } from '@/types';

export interface RiskCheckResult {
  approved: boolean;
  reason: string | null;
  triggeredRules: RiskRule[];
  severity: RiskSeverity;
}

/**
 * 风控检查核心逻辑
 * 按层级从高到低依次检查，任一层级拒绝则整体拒绝
 */
export async function evaluateRisk(
  intent: OrderIntent,
  rules: RiskRule[],
  context: {
    accountBalance: number;
    accountOpenOrders: number;
    strategyOpenPositions: number;
    symbolOpenPositions: number;
    dailyOrderCount: number;
    dailyPnl: number;
  }
): Promise<RiskCheckResult> {
  const triggeredRules: RiskRule[] = [];
  let maxSeverity: RiskSeverity = 'info';
  const activeRules = rules.filter((r) => r.is_active);

  // 按层级排序检查: account > exchange > strategy > symbol > order
  const levelOrder: RiskLevel[] = ['account', 'exchange', 'strategy', 'symbol', 'order'];

  for (const level of levelOrder) {
    const levelRules = activeRules.filter((r) => r.level === level);
    for (const rule of levelRules) {
      const result = checkRule(rule, intent, context);
      if (result.triggered) {
        triggeredRules.push(rule);
        if (rule.action === 'reject') {
          return {
            approved: false,
            reason: result.reason,
            triggeredRules,
            severity: 'critical',
          };
        }
        if (rule.action === 'circuit_break') {
          maxSeverity = 'critical';
        } else if (maxSeverity !== 'critical') {
          maxSeverity = 'warning';
        }
      }
    }
  }

  return {
    approved: triggeredRules.filter((r) => r.action === 'reject').length === 0,
    reason: triggeredRules.length > 0
      ? `触发 ${triggeredRules.length} 条风控规则，最高级别: ${maxSeverity}`
      : null,
    triggeredRules,
    severity: maxSeverity,
  };
}

function checkRule(
  rule: RiskRule,
  intent: OrderIntent,
  context: {
    accountBalance: number;
    accountOpenOrders: number;
    strategyOpenPositions: number;
    symbolOpenPositions: number;
    dailyOrderCount: number;
    dailyPnl: number;
  }
): { triggered: boolean; reason: string } {
  const threshold = Number(rule.threshold);
  const orderValue = Number(intent.quantity) * (Number(intent.price) || 1);

  switch (rule.rule_type) {
    case 'max_position':
      if (context.strategyOpenPositions >= threshold) {
        return { triggered: true, reason: `策略持仓数 ${context.strategyOpenPositions} 超过上限 ${threshold}` };
      }
      break;
    case 'max_loss':
      if (Math.abs(context.dailyPnl) >= threshold) {
        return { triggered: true, reason: `当日亏损 ${Math.abs(context.dailyPnl).toFixed(2)} 超过上限 ${threshold}` };
      }
      break;
    case 'max_order_size':
      if (orderValue >= threshold) {
        return { triggered: true, reason: `订单金额 ${orderValue.toFixed(2)} 超过上限 ${threshold}` };
      }
      break;
    case 'daily_limit':
      if (context.dailyOrderCount >= threshold) {
        return { triggered: true, reason: `当日订单数 ${context.dailyOrderCount} 超过上限 ${threshold}` };
      }
      break;
    case 'max_drawdown':
      if (context.dailyPnl / context.accountBalance <= -threshold) {
        return { triggered: true, reason: `最大回撤超过 ${threshold * 100}%` };
      }
      break;
    case 'concentration_limit':
      if (context.symbolOpenPositions >= threshold) {
        return { triggered: true, reason: `交易对 ${intent.symbol} 持仓 ${context.symbolOpenPositions} 超过上限 ${threshold}` };
      }
      break;
  }

  return { triggered: false, reason: '' };
}

/**
 * 生成风控事件记录
 */
export function createRiskEvent(
  rule: RiskRule,
  intentId: string,
  severity: RiskSeverity,
  message: string
): Omit<RiskEvent, 'id' | 'created_at'> {
  return {
    rule_id: rule.id,
    intent_id: intentId,
    level: rule.level,
    severity,
    message,
    detail_json: {
      rule_type: rule.rule_type,
      threshold: rule.threshold,
      action: rule.action,
    },
  };
}
