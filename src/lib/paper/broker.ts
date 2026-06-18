/**
 * 模拟盘 PaperBroker
 * 模拟订单执行、持仓管理和盈亏计算
 * 不连接真实交易所
 */

import type { Order, Position, PaperOrderRequest, OrderSide } from '@/types';
import { v4 as uuidv4 } from 'uuid';

interface PaperState {
  positions: Map<string, Position>;     // key: symbol_side
  orders: Order[];
  balance: number;
  nextOrderId: number;
}

/**
 * PaperBroker 单例管理
 */
const paperBrokers = new Map<string, PaperState>();

function getBroker(accountId: string): PaperState {
  if (!paperBrokers.has(accountId)) {
    paperBrokers.set(accountId, {
      positions: new Map(),
      orders: [],
      balance: 100000, // 默认10万美元
      nextOrderId: 1000,
    });
  }
  return paperBrokers.get(accountId)!;
}

/**
 * 提交模拟订单
 */
export function submitPaperOrder(
  accountId: string,
  request: PaperOrderRequest,
  currentPrice: number
): Order {
  const broker = getBroker(accountId);
  const execPrice = request.order_type === 'market' ? currentPrice : (request.price ?? currentPrice);

  const order: Order = {
    id: uuidv4(),
    intent_id: null,
    strategy_id: request.strategy_id,
    account_id: accountId,
    exchange_order_id: `PAPER-${broker.nextOrderId++}`,
    symbol: request.symbol,
    side: request.side,
    order_type: request.order_type,
    quantity: String(request.quantity),
    price: String(execPrice),
    filled_quantity: String(request.quantity),
    avg_fill_price: String(execPrice),
    fee: String(execPrice * request.quantity * 0.0006), // 模拟0.06%手续费
    status: 'filled',
    error_message: null,
    is_paper: true,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  broker.orders.push(order);

  // 更新持仓
  const posKey = `${request.symbol}_${request.side === 'buy' ? 'long' : 'short'}`;
  const existing = broker.positions.get(posKey);

  if (existing) {
    const prevQty = Number(existing.quantity);
    const prevPrice = Number(existing.entry_price);
    const newQty = prevQty + request.quantity;
    const avgPrice = (prevQty * prevPrice + request.quantity * execPrice) / newQty;

    existing.quantity = String(newQty);
    existing.entry_price = String(avgPrice);
    existing.mark_price = String(currentPrice);
    existing.updated_at = new Date().toISOString();
  } else {
    const position: Position = {
      id: uuidv4(),
      account_id: accountId,
      strategy_id: request.strategy_id,
      symbol: request.symbol,
      side: request.side === 'buy' ? 'long' : 'short',
      quantity: String(request.quantity),
      entry_price: String(execPrice),
      mark_price: String(currentPrice),
      unrealized_pnl: '0',
      leverage: 1,
      is_paper: true,
      opened_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    broker.positions.set(posKey, position);
  }

  return order;
}

/**
 * 获取模拟持仓
 */
export function getPaperPositions(accountId: string): Position[] {
  const broker = getBroker(accountId);
  return Array.from(broker.positions.values());
}

/**
 * 获取模拟订单
 */
export function getPaperOrders(accountId: string, symbol?: string): Order[] {
  const broker = getBroker(accountId);
  let orders = broker.orders;
  if (symbol) {
    orders = orders.filter((o) => o.symbol === symbol);
  }
  return orders;
}

/**
 * 更新模拟持仓的标记价格和未实现盈亏
 */
export function updatePaperMarkPrices(accountId: string, prices: Record<string, number>): void {
  const broker = getBroker(accountId);
  for (const [key, position] of broker.positions) {
    const markPrice = prices[position.symbol];
    if (markPrice !== undefined) {
      position.mark_price = String(markPrice);
      const entryPrice = Number(position.entry_price);
      const qty = Number(position.quantity);
      const direction = position.side === 'long' ? 1 : -1;
      position.unrealized_pnl = String(direction * (markPrice - entryPrice) * qty);
      position.updated_at = new Date().toISOString();
    }
  }
}

/**
 * 获取模拟账户余额
 */
export function getPaperBalance(accountId: string): number {
  const broker = getBroker(accountId);
  let unrealizedPnl = 0;
  for (const position of broker.positions.values()) {
    unrealizedPnl += Number(position.unrealized_pnl || 0);
  }
  return broker.balance + unrealizedPnl;
}
