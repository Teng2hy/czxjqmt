import { pgTable, serial, bigserial, varchar, timestamp, boolean, integer, numeric, jsonb, text, index } from "drizzle-orm/pg-core"
import { sql } from "drizzle-orm"

// 系统表 - 禁止删除
export const healthCheck = pgTable("health_check", {
  id: serial().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true, mode: 'string' }).defaultNow(),
});

// ============================================================
// 1. 交易所配置
// ============================================================
export const exchanges = pgTable("exchanges", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  name: varchar("name", { length: 64 }).notNull(),           // Gate, Binance, OKX etc.
  slug: varchar("slug", { length: 32 }).notNull().unique(),   // gate, binance, okx
  is_active: boolean("is_active").default(true).notNull(),
  config: jsonb("config"),                                     // 交易所特定配置
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updated_at: timestamp("updated_at", { withTimezone: true }),
});

// ============================================================
// 2. 账户与API Key管理
// ============================================================
export const accounts = pgTable("accounts", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  name: varchar("name", { length: 128 }).notNull(),
  exchange_id: varchar("exchange_id", { length: 36 }).notNull().references(() => exchanges.id),
  mode: varchar("mode", { length: 16 }).notNull().default("testnet"), // testnet / live
  is_active: boolean("is_active").default(true).notNull(),
  balance_json: jsonb("balance_json"),                          // 余额快照
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updated_at: timestamp("updated_at", { withTimezone: true }),
}, (table) => [
  index("accounts_exchange_id_idx").on(table.exchange_id),
]);

export const apiKeys = pgTable("api_keys", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  account_id: varchar("account_id", { length: 36 }).notNull().references(() => accounts.id),
  label: varchar("label", { length: 64 }).notNull(),           // 标注用途
  encrypted_key: text("encrypted_key").notNull(),              // AES加密后的API Key
  encrypted_secret: text("encrypted_secret").notNull(),        // AES加密后的API Secret
  key_mask: varchar("key_mask", { length: 32 }),               // 显示用掩码: abc***xyz
  is_valid: boolean("is_valid").default(true).notNull(),
  last_validated_at: timestamp("last_validated_at", { withTimezone: true }),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("api_keys_account_id_idx").on(table.account_id),
]);

// ============================================================
// 3. 行情数据
// ============================================================
export const klines = pgTable("klines", {
  id: bigserial("id", { mode: "bigint" }).primaryKey(),
  exchange_slug: varchar("exchange_slug", { length: 32 }).notNull(),
  symbol: varchar("symbol", { length: 32 }).notNull(),         // BTC/USDT
  timeframe: varchar("timeframe", { length: 8 }).notNull(),    // 1m, 5m, 1h, 1d
  open_time: timestamp("open_time", { withTimezone: true }).notNull(),
  open: numeric("open", { precision: 20, scale: 8 }).notNull(),
  high: numeric("high", { precision: 20, scale: 8 }).notNull(),
  low: numeric("low", { precision: 20, scale: 8 }).notNull(),
  close: numeric("close", { precision: 20, scale: 8 }).notNull(),
  volume: numeric("volume", { precision: 20, scale: 8 }).notNull(),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("klines_exchange_symbol_tf_idx").on(table.exchange_slug, table.symbol, table.timeframe),
  index("klines_open_time_idx").on(table.open_time),
]);

// ============================================================
// 4. 策略管理
// ============================================================
export const strategies = pgTable("strategies", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  name: varchar("name", { length: 128 }).notNull(),
  description: text("description"),
  type: varchar("type", { length: 32 }).notNull().default("custom"), // grid, macd, custom
  version: integer("version").notNull().default(1),
  params_json: jsonb("params_json"),                             // 当前生效参数
  code: text("code"),                                            // 策略代码
  is_active: boolean("is_active").default(false).notNull(),
  status: varchar("status", { length: 16 }).notNull().default("draft"), // draft, running, paused, stopped
  account_id: varchar("account_id", { length: 36 }).references(() => accounts.id),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updated_at: timestamp("updated_at", { withTimezone: true }),
}, (table) => [
  index("strategies_account_id_idx").on(table.account_id),
  index("strategies_status_idx").on(table.status),
]);

export const strategyVersions = pgTable("strategy_versions", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  strategy_id: varchar("strategy_id", { length: 36 }).notNull().references(() => strategies.id),
  version: integer("version").notNull(),
  params_json: jsonb("params_json"),
  code: text("code"),
  change_note: text("change_note"),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("strategy_versions_strategy_id_idx").on(table.strategy_id),
]);

// ============================================================
// 5. 订单意图与订单
// ============================================================
export const orderIntents = pgTable("order_intents", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  strategy_id: varchar("strategy_id", { length: 36 }).notNull().references(() => strategies.id),
  account_id: varchar("account_id", { length: 36 }).notNull().references(() => accounts.id),
  symbol: varchar("symbol", { length: 32 }).notNull(),
  side: varchar("side", { length: 8 }).notNull(),               // buy / sell
  order_type: varchar("order_type", { length: 16 }).notNull(),  // market / limit
  quantity: numeric("quantity", { precision: 20, scale: 8 }).notNull(),
  price: numeric("price", { precision: 20, scale: 8 }),
  risk_status: varchar("risk_status", { length: 16 }).notNull().default("pending"), // pending, approved, rejected
  risk_reason: text("risk_reason"),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("order_intents_strategy_id_idx").on(table.strategy_id),
  index("order_intents_account_id_idx").on(table.account_id),
  index("order_intents_risk_status_idx").on(table.risk_status),
]);

export const orders = pgTable("orders", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  intent_id: varchar("intent_id", { length: 36 }).references(() => orderIntents.id),
  strategy_id: varchar("strategy_id", { length: 36 }).notNull().references(() => strategies.id),
  account_id: varchar("account_id", { length: 36 }).notNull().references(() => accounts.id),
  exchange_order_id: varchar("exchange_order_id", { length: 64 }),
  symbol: varchar("symbol", { length: 32 }).notNull(),
  side: varchar("side", { length: 8 }).notNull(),
  order_type: varchar("order_type", { length: 16 }).notNull(),
  quantity: numeric("quantity", { precision: 20, scale: 8 }).notNull(),
  price: numeric("price", { precision: 20, scale: 8 }),
  filled_quantity: numeric("filled_quantity", { precision: 20, scale: 8 }).default("0"),
  avg_fill_price: numeric("avg_fill_price", { precision: 20, scale: 8 }),
  fee: numeric("fee", { precision: 20, scale: 8 }),
  status: varchar("status", { length: 16 }).notNull().default("created"), // created, submitted, partial, filled, cancelled, failed
  error_message: text("error_message"),
  is_paper: boolean("is_paper").default(false).notNull(),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updated_at: timestamp("updated_at", { withTimezone: true }),
}, (table) => [
  index("orders_strategy_id_idx").on(table.strategy_id),
  index("orders_account_id_idx").on(table.account_id),
  index("orders_status_idx").on(table.status),
  index("orders_symbol_idx").on(table.symbol),
  index("orders_created_at_idx").on(table.created_at),
]);

// ============================================================
// 6. 持仓
// ============================================================
export const positions = pgTable("positions", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  account_id: varchar("account_id", { length: 36 }).notNull().references(() => accounts.id),
  strategy_id: varchar("strategy_id", { length: 36 }).references(() => strategies.id),
  symbol: varchar("symbol", { length: 32 }).notNull(),
  side: varchar("side", { length: 8 }).notNull(),               // long / short
  quantity: numeric("quantity", { precision: 20, scale: 8 }).notNull(),
  entry_price: numeric("entry_price", { precision: 20, scale: 8 }).notNull(),
  mark_price: numeric("mark_price", { precision: 20, scale: 8 }),
  unrealized_pnl: numeric("unrealized_pnl", { precision: 20, scale: 8 }),
  leverage: integer("leverage").default(1),
  is_paper: boolean("is_paper").default(false).notNull(),
  opened_at: timestamp("opened_at", { withTimezone: true }).defaultNow().notNull(),
  updated_at: timestamp("updated_at", { withTimezone: true }),
}, (table) => [
  index("positions_account_id_idx").on(table.account_id),
  index("positions_strategy_id_idx").on(table.strategy_id),
  index("positions_symbol_idx").on(table.symbol),
]);

// ============================================================
// 7. 风控规则与事件
// ============================================================
export const riskRules = pgTable("risk_rules", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  level: varchar("level", { length: 16 }).notNull(),            // account, exchange, strategy, symbol, order
  target_id: varchar("target_id", { length: 36 }),              // 关联的 account/exchange/strategy/symbol id
  rule_type: varchar("rule_type", { length: 32 }).notNull(),    // max_position, max_loss, max_order_size, daily_limit
  threshold: numeric("threshold", { precision: 20, scale: 8 }).notNull(),
  action: varchar("action", { length: 16 }).notNull().default("reject"), // reject, warn, circuit_break
  is_active: boolean("is_active").default(true).notNull(),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updated_at: timestamp("updated_at", { withTimezone: true }),
}, (table) => [
  index("risk_rules_level_idx").on(table.level),
  index("risk_rules_rule_type_idx").on(table.rule_type),
]);

export const riskEvents = pgTable("risk_events", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  rule_id: varchar("rule_id", { length: 36 }).references(() => riskRules.id),
  intent_id: varchar("intent_id", { length: 36 }).references(() => orderIntents.id),
  level: varchar("level", { length: 16 }).notNull(),
  severity: varchar("severity", { length: 16 }).notNull().default("warning"), // info, warning, critical
  message: text("message").notNull(),
  detail_json: jsonb("detail_json"),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("risk_events_level_idx").on(table.level),
  index("risk_events_severity_idx").on(table.severity),
  index("risk_events_created_at_idx").on(table.created_at),
]);

// ============================================================
// 8. 回测结果
// ============================================================
export const backtestResults = pgTable("backtest_results", {
  id: varchar("id", { length: 36 }).primaryKey().default(sql`gen_random_uuid()`),
  strategy_id: varchar("strategy_id", { length: 36 }).notNull().references(() => strategies.id),
  symbol: varchar("symbol", { length: 32 }).notNull(),
  timeframe: varchar("timeframe", { length: 8 }).notNull(),
  start_date: timestamp("start_date", { withTimezone: true }).notNull(),
  end_date: timestamp("end_date", { withTimezone: true }).notNull(),
  initial_capital: numeric("initial_capital", { precision: 20, scale: 8 }).notNull(),
  final_capital: numeric("final_capital", { precision: 20, scale: 8 }).notNull(),
  total_return: numeric("total_return", { precision: 10, scale: 4 }),
  max_drawdown: numeric("max_drawdown", { precision: 10, scale: 4 }),
  win_rate: numeric("win_rate", { precision: 10, scale: 4 }),
  profit_factor: numeric("profit_factor", { precision: 10, scale: 4 }),
  sharpe_ratio: numeric("sharpe_ratio", { precision: 10, scale: 4 }),
  total_trades: integer("total_trades"),
  params_json: jsonb("params_json"),
  trades_json: jsonb("trades_json"),                             // 交易明细
  equity_curve_json: jsonb("equity_curve_json"),                 // 权益曲线
  status: varchar("status", { length: 16 }).notNull().default("pending"), // pending, running, completed, failed
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("backtest_results_strategy_id_idx").on(table.strategy_id),
  index("backtest_results_status_idx").on(table.status),
]);

// ============================================================
// 9. 审计日志
// ============================================================
export const auditLogs = pgTable("audit_logs", {
  id: bigserial("id", { mode: "bigint" }).primaryKey(),
  action: varchar("action", { length: 64 }).notNull(),          // order.create, strategy.start, risk.trigger
  actor: varchar("actor", { length: 128 }),                      // 操作者
  resource_type: varchar("resource_type", { length: 32 }),      // order, strategy, account
  resource_id: varchar("resource_id", { length: 36 }),
  detail_json: jsonb("detail_json"),
  ip_address: varchar("ip_address", { length: 45 }),
  created_at: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => [
  index("audit_logs_action_idx").on(table.action),
  index("audit_logs_resource_type_idx").on(table.resource_type),
  index("audit_logs_created_at_idx").on(table.created_at),
]);
