/**
 * 订单状态机
 * 
 * 状态流转:
 *   created → submitted → partial → filled
 *                      ↘ cancelled
 *   created → failed
 *   submitted → failed
 */

import type { OrderStatus } from '@/types';

interface StateTransition {
  from: OrderStatus;
  to: OrderStatus[];
}

const VALID_TRANSITIONS: StateTransition[] = [
  { from: 'created', to: ['submitted', 'failed'] },
  { from: 'submitted', to: ['partial', 'filled', 'cancelled', 'failed'] },
  { from: 'partial', to: ['filled', 'cancelled', 'failed'] },
  { from: 'filled', to: [] },
  { from: 'cancelled', to: [] },
  { from: 'failed', to: [] },
];

/**
 * 验证状态转换是否合法
 */
export function isValidTransition(from: OrderStatus, to: OrderStatus): boolean {
  const rule = VALID_TRANSITIONS.find((t) => t.from === from);
  if (!rule) return false;
  return rule.to.includes(to);
}

/**
 * 执行状态转换，返回新状态或抛出异常
 */
export function transitionOrderStatus(current: OrderStatus, target: OrderStatus): OrderStatus {
  if (!isValidTransition(current, target)) {
    throw new Error(`非法状态转换: ${current} → ${target}`);
  }
  return target;
}

/**
 * 判断是否为终态
 */
export function isTerminalStatus(status: OrderStatus): boolean {
  return ['filled', 'cancelled', 'failed'].includes(status);
}

/**
 * 获取当前状态可转换的目标状态
 */
export function getNextStates(status: OrderStatus): OrderStatus[] {
  const rule = VALID_TRANSITIONS.find((t) => t.from === status);
  return rule ? rule.to : [];
}
