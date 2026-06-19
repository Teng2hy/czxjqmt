// ============================================================
// 玄鲸量化交易系统 - 核心类型定义
// ============================================================

// --- 交易所相关 ---
export type ExchangeSlug = 'gate' | 'binance' | 'okx' | string;
export type MarketType = 'spot' | 'swap'; // 现货 / USDT永续合约
export type AccountMode = 'testnet' | 'live';

export interface ExchangeConfig {
  slug: ExchangeSlug;
  name: string;
  supportsSpot: boolean;
  supportsSwap: boolean;
  rateLimit: number;
}

// --- 交易所 ---
export interface Exchange {
  id: string;
  name: string;
  slug: ExchangeSlug;
  is_active: boolean;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string | null;
}

// --- 账户与API Key ---
export interface Account {
  id: string;
  name: string;
  exchange_id: string;
  mode: AccountMode;
  is_active: boolean;
  balance_json: Record<string, number> | null;
  created_at: string;
  updated_at: string | null;
  exchange_name?: string;
  exchange_slug?: ExchangeSlug;
}

export interface ApiKeyCreateInput {
  account_id: string;
  label: string;
  api_key: string;
  api_secret: string;
}

export interface ApiKeyDisplay {
  id: string;
  account_id: string;
  label: string;
  key_mask: string;
  is_valid: boolean;
  last_validated_at: string | null;
  created_at: string;
}

// --- 行情数据 ---
export type Timeframe = '1m' | '5m' | '15m' | '30m' | '1h' | '4h' | '1d' | '1w';

export interface Kline {
  id: number;
  exchange_slug: string;
  symbol: string;
  timeframe: Timeframe;
  open_time: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: string;
}

export interface Ticker {
  symbol: string;
  last: number;
  bid: number;
  ask: number;
  high24h: number;
  low24h: number;
  volume24h: number;
  change24h: number;
}

// --- 策略管理 ---
export type StrategyType = 'grid' | 'macd' | 'rsi' | 'bollinger' | 'ma_cross' | 'trend_pullback_vwap_atr' | 'custom';
export type StrategyStatus = 'draft' | 'running' | 'paused' | 'stopped' | 'error' | 'published';

export interface Strategy {
  id: string;
  name: string;
  description: string | null;
  type: StrategyType;
  version: number;
  params_json: Record<string, unknown> | null;
  code: string | null;
  is_active: boolean;
  status: StrategyStatus;
  account_id: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface StrategyVersion {
  id: string;
  strategy_id: string;
  version: number;
  version_tag: string | null;
  params_json: Record<string, unknown> | null;
  code: string | null;
  change_note: string | null;
  status: VersionStatus;
  created_at: string;
}

export interface StrategyTemplate {
  type: StrategyType;
  name: string;
  description: string;
  default_params: Record<string, unknown>;
  param_schema: ParamField[];
}

export interface ParamField {
  key: string;
  label: string;
  type: 'number' | 'string' | 'boolean' | 'select';
  default: unknown;
  required: boolean;
  options?: { label: string; value: string }[];
}

// --- 订单意图 ---
export type OrderSide = 'buy' | 'sell';
export type OrderType = 'market' | 'limit';
export type RiskStatus = 'pending' | 'approved' | 'rejected';

export interface OrderIntent {
  id: string;
  strategy_id: string;
  account_id: string;
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  quantity: string;
  price: string | null;
  risk_status: RiskStatus;
  risk_reason: string | null;
  created_at: string;
}

// --- 订单 ---
export type OrderStatus = 'pending' | 'submitted' | 'partial' | 'filled' | 'canceled' | 'rejected' | 'error';

export interface Order {
  id: string;
  intent_id: string | null;
  strategy_id: string;
  account_id: string;
  exchange_order_id: string | null;
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  quantity: string;
  price: string | null;
  filled_quantity: string;
  avg_fill_price: string | null;
  fee: string | null;
  status: OrderStatus;
  error_message: string | null;
  is_paper: boolean;
  created_at: string;
  updated_at: string | null;
}

// --- 持仓 ---
export type PositionSide = 'long' | 'short';

export interface Position {
  id: string;
  account_id: string;
  strategy_id: string | null;
  symbol: string;
  side: PositionSide;
  quantity: string;
  entry_price: string;
  mark_price: string | null;
  unrealized_pnl: string | null;
  leverage: number;
  is_paper: boolean;
  opened_at: string;
  updated_at: string | null;
}

// --- 风控 ---
export type RiskLevel = 'account' | 'exchange' | 'strategy' | 'symbol' | 'order';
export type RiskRuleType = 'max_position' | 'max_loss' | 'max_order_size' | 'daily_limit' | 'max_drawdown' | 'concentration_limit';
export type RiskAction = 'reject' | 'warn' | 'circuit_break';
export type RiskSeverity = 'info' | 'warning' | 'critical';

export interface RiskRule {
  id: string;
  level: RiskLevel;
  target_id: string | null;
  rule_type: RiskRuleType;
  threshold: number;
  action: RiskAction;
  is_active: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface RiskEvent {
  id: string;
  rule_id: string | null;
  intent_id: string | null;
  level: RiskLevel;
  severity: RiskSeverity;
  message: string;
  detail_json: Record<string, unknown> | null;
  created_at: string;
}

// --- 回测 ---
export type BacktestStatus = 'pending' | 'running' | 'completed' | 'failed';

export interface BacktestResult {
  id: string;
  strategy_id: string;
  symbol: string;
  timeframe: Timeframe;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_capital: number;
  total_return: number | null;
  max_drawdown: number | null;
  win_rate: number | null;
  profit_factor: number | null;
  sharpe_ratio: number | null;
  total_trades: number | null;
  params_json: Record<string, unknown> | null;
  status: BacktestStatus;
  created_at: string;
}

export interface BacktestRequest {
  strategy_id: string;
  symbol: string;
  timeframe: Timeframe;
  start_date: string;
  end_date: string;
  initial_capital: number;
  params?: Record<string, unknown>;
}

// --- 模拟盘 ---
export interface PaperOrderRequest {
  strategy_id: string;
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  quantity: number;
  price?: number;
}

export interface PaperPosition {
  id: string;
  account_id: string | null;
  strategy_id: string | null;
  symbol: string;
  side: string;
  quantity: string;
  entry_price: string;
  mark_price: string | null;
  unrealized_pnl: string | null;
  leverage: number;
  is_paper: boolean;
  opened_at: string;
  updated_at: string | null;
}

export interface PaperOrder {
  id: string;
  intent_id: string | null;
  strategy_id: string | null;
  account_id: string | null;
  exchange_order_id: string | null;
  symbol: string;
  side: string;
  order_type: string;
  quantity: string;
  price: string | null;
  filled_quantity: string;
  avg_fill_price: string | null;
  fee: string | null;
  status: string;
  error_message: string | null;
  is_paper: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface PaperState {
  positions: PaperPosition[];
  orders: PaperOrder[];
  balance: number;
}

// --- 审计日志 ---
export interface AuditLog {
  id: number;
  action: string;
  actor: string | null;
  resource_type: string | null;
  resource_id: string | null;
  detail: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

// --- Dashboard ---
export interface DashboardStats {
  active_strategies: number;
  open_positions: number;
  total_pnl: number;
  today_orders: number;
  risk_alerts: number;
  paper_pnl: number;
}

// --- 通用 ---
export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
}

// --- 交易对规则 (Instrument Rules) ---
export interface InstrumentRule {
  id: string;
  exchange_slug: string;
  symbol: string;
  market_type: 'spot' | 'swap';
  price_precision: number;
  quantity_precision: number;
  price_tick: number;
  quantity_step: number;
  min_quantity: number;
  min_notional: number;
  max_quantity: number;
  max_leverage: number;
  contract_size: number;
  raw_info: Record<string, unknown>;
  is_active: boolean;
  synced_at: string | null;
  created_at: string;
  updated_at: string | null;
}

// --- 策略版本 (扩展) ---
export type VersionStatus = 'draft' | 'published' | 'archived';

export interface StrategyVersionDetail {
  id: string;
  strategy_id: string;
  version: number;
  version_tag: string | null;
  params_json: Record<string, unknown> | null;
  code: string | null;
  change_note: string | null;
  status: VersionStatus;
  created_at: string;
}

// --- 监控与健康检查 ---
export interface ComponentHealth {
  status: 'healthy' | 'degraded' | 'unhealthy';
  message?: string;
  latency_ms?: number;
}

export interface SystemHealth {
  status: 'healthy' | 'degraded' | 'unhealthy';
  database: ComponentHealth;
  redis: ComponentHealth;
  exchanges: Record<string, ComponentHealth>;
  workers: ComponentHealth;
  timestamp: string;
}

// --- 行情下载任务 ---
export interface KlineFetchRequest {
  exchange_slug: string;
  symbol: string;
  timeframe: Timeframe;
  start_date?: string;
  end_date?: string;
  limit?: number;
}

export interface MarketTicker {
  symbol: string;
  last: number;
  bid: number;
  ask: number;
  high: number;
  low: number;
  volume: number;
  change: number;
  timestamp: number;
}

// --- 熔断器 ---
export type BreakerLevel = 'alert' | 'pause_new' | 'pause_all' | 'emergency_close';

export interface CircuitBreakerStatus {
  current_level: BreakerLevel;
  is_paused: boolean;
  pause_reason: string;
  pending_recovery: boolean;
  can_open_new_position: boolean;
  can_trade: boolean;
  triggers: Record<string, { count: number; last_triggered_at: string | null }>;
  rules: { trigger: string; level: BreakerLevel; threshold: number; enabled: boolean }[];
}

// --- 实盘防护 ---
export interface LiveGuardChecklist {
  can_enable: boolean;
  checks: { name: string; passed: boolean; message: string }[];
  failed_count: number;
  passed_count: number;
}

// --- WebSocket 实时行情 ---
export interface WsTickerData {
  symbol: string;
  last: number;
  bid: number;
  ask: number;
  high24h: number;
  low24h: number;
  volume24h: number;
  change24h: number;
  timestamp: number;
}

export interface WsKlineData {
  symbol: string;
  timeframe: string;
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export type WsChannel = 'ticker' | 'kline' | 'trade';

export interface WsSubscription {
  channel: WsChannel;
  symbol: string;
  timeframe?: string;
}

export interface WsConnectionState {
  status: 'connecting' | 'connected' | 'disconnected' | 'reconnecting';
  lastMessageAt: number | null;
  subscriptions: string[];
}

// --- 批量订单 ---
export interface BatchOrderItem {
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  quantity: number;
  price?: number;
  strategy_id?: string;
}

export interface BatchOrderResult {
  total: number;
  succeeded: number;
  failed: number;
  results: { symbol: string; side: string; success: boolean; order_id?: string; error?: string }[];
}

// --- 回测增强 ---
export interface BacktestDetail {
  id: string;
  strategy_id: string;
  symbol: string;
  timeframe: Timeframe;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_capital: number;
  total_return: number;
  max_drawdown: number;
  win_rate: number;
  profit_factor: number;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  calmar_ratio: number | null;
  total_trades: number;
  avg_profit: number | null;
  avg_loss: number | null;
  max_consecutive_wins: number | null;
  max_consecutive_losses: number | null;
  params_json: Record<string, unknown> | null;
  equity_curve: number[] | null;
  drawdown_curve: number[] | null;
  daily_pnl: number[] | null;
  pnl_distribution: number[] | null;
  status: BacktestStatus;
  created_at: string;
}

export interface ParamOptimizeRequest {
  strategy_type: StrategyType;
  symbol: string;
  timeframe: Timeframe;
  start_date: string;
  end_date: string;
  initial_capital: number;
  base_params: Record<string, unknown>;
  param_ranges: Record<string, number[]>;
  optimize_target: 'total_return' | 'sharpe_ratio' | 'win_rate';
}

export interface ParamOptimizeResult {
  best_params: Record<string, unknown>;
  best_score: number;
  optimize_target: string;
  total_combinations: number;
  results: {
    params: Record<string, unknown>;
    total_return: number;
    sharpe_ratio: number | null;
    win_rate: number;
    max_drawdown: number;
    total_trades: number;
  }[];
}

// --- 交易所配置 ---
export interface ExchangeInfo {
  slug: ExchangeSlug;
  name: string;
  capabilities: string[];
  fee_rates: { maker: number; taker: number };
}

// --- 系统监控 ---
export interface SystemStatusResponse {
  overall_status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  system: {
    python_version: string;
    platform: string;
    cpu_count: number;
    uptime_seconds: number;
  };
  components: {
    database: Record<string, unknown>;
    circuit_breakers: Record<string, { name: string; state: string; failure_count: number }>;
    alert_stats: { counts: Record<string, number>; total: number; active_rules: number };
    connection_pool: Record<string, unknown>;
    [key: string]: unknown;
  };
  alert_stats: { counts: Record<string, number>; total: number; active_rules: number };
}

export interface AlertItem {
  id: string;
  type: string;
  level: string;
  message: string;
  detail: Record<string, unknown>;
  created_at: number;
}

// --- Dashboard Pro ---
export interface DashboardProData {
  total_equity: number;
  today_pnl: number;
  total_return_pct: number;
  active_strategies: number;
  open_positions: number;
  today_trades: number;
  risk_level: string;
  position_distribution: { symbol: string; value: number; pct: number }[];
  pnl_distribution: { range: string; count: number }[];
  equity_curve: { date: string; equity: number; pnl: number }[];
  drawdown_curve: { date: string; drawdown: number }[];
  recent_alerts: { id: string; level: string; severity: string; message: Record<string, unknown>; created_at: string }[];
  strategy_performance: { name: string; type: string; pnl: number; win_rate: number; trades: number }[];
}

// --- 绩效归因 ---
export interface PerformanceMetrics {
  return_metrics: {
    cumulative_return: number;
    annualized_return: number;
    monthly_avg_return: number;
    max_monthly_gain: number;
    max_monthly_loss: number;
    daily_returns: { date: string; return_pct: number }[];
  };
  risk_metrics: {
    max_drawdown: number;
    max_drawdown_duration_days: number;
    daily_volatility: number;
    weekly_volatility: number;
    monthly_volatility: number;
    sharpe_ratio: number;
    sortino_ratio: number;
    calmar_ratio: number;
    var_95: number;
  };
  trade_stats: {
    total_trades: number;
    win_rate: number;
    profit_loss_ratio: number;
    avg_holding_time_hours: number;
    avg_win_pct: number;
    avg_loss_pct: number;
    by_symbol: { symbol: string; trades: number; pnl: number; win_rate: number }[];
    by_strategy: { strategy: string; trades: number; pnl: number; win_rate: number }[];
    by_direction: { long_trades: number; short_trades: number; long_pnl: number; short_pnl: number };
  };
  chart_data: {
    equity_curve: { date: string; equity: number; benchmark?: number }[];
    drawdown_curve: { date: string; drawdown: number }[];
    daily_pnl: { date: string; pnl: number }[];
    monthly_heatmap: { month: string; return_pct: number }[];
    pnl_distribution: { range: string; count: number }[];
  };
}

// --- 资金管理 ---
export interface FundsOverview {
  total_assets: number;
  available: number;
  frozen: number;
  position_value: number;
  cumulative_pnl: number;
  today_pnl: number;
  return_pct: number;
  accounts: {
    exchange: string;
    account_id: string;
    total: number;
    available: number;
    frozen: number;
    position_value: number;
    pnl: number;
  }[];
}

export interface FundsDetail {
  id: string;
  type: 'deposit' | 'withdrawal' | 'fee' | 'trade' | 'funding' | 'transfer';
  amount: number;
  currency: string;
  description: string;
  exchange: string;
  created_at: string;
}

export interface PositionDetail {
  id: string;
  symbol: string;
  side: 'long' | 'short';
  size: number;
  entry_price: number;
  current_price: number;
  unrealized_pnl: number;
  pnl_pct: number;
  leverage: number;
  stop_loss: number | null;
  take_profit: number | null;
  exchange: string;
  account_id: string;
  created_at: string;
}

// --- 实盘交易 ---
export interface TradingOrderRequest {
  account_id: string;
  symbol: string;
  side: 'buy' | 'sell';
  type: 'market' | 'limit';
  amount: number;
  price?: number;
  stop_loss?: number;
  take_profit?: number;
  leverage?: number;
}

export interface LiveTradingStatus {
  enabled: boolean;
  mode: 'testnet' | 'live';
  checklist: { item: string; passed: boolean; description: string }[];
  safeguards: {
    max_single_amount: number;
    max_daily_loss_pct: number;
    max_consecutive_losses: number;
    max_positions: number;
    max_position_pct: number;
    max_drawdown_auto_pause: number;
  };
}

// --- 策略编辑器 ---
export interface StrategySyntaxCheck {
  valid: boolean;
  errors: { line: number; col: number; message: string; severity: 'error' | 'warning' }[];
}

export interface StrategyValidation {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

// --- 通知系统 ---
export interface NotificationItem {
  id: string;
  type: 'trade' | 'risk' | 'strategy' | 'system';
  level: 'info' | 'warning' | 'error' | 'critical';
  title: string;
  message: string;
  read: boolean;
  created_at: string;
}

export interface NotificationChannel {
  id: string;
  type: 'in_app' | 'email' | 'webhook';
  name: string;
  enabled: boolean;
  config: Record<string, unknown>;
}

export interface NotificationPreference {
  event_type: string;
  channels: string[];
  enabled: boolean;
  quiet_hours_start?: string;
  quiet_hours_end?: string;
  rate_limit_per_hour?: number;
}

// --- 复制跟随 ---
export interface SignalSource {
  id: string;
  name: string;
  owner_id: string;
  owner_name: string;
  visibility: 'public' | 'private';
  symbols: string[];
  direction: 'long' | 'short' | 'both';
  default_stop_loss_pct: number;
  default_take_profit_pct: number;
  total_trades: number;
  win_rate: number;
  total_return_pct: number;
  max_drawdown_pct: number;
  subscriber_count: number;
  is_active: boolean;
  created_at: string;
}

export interface FollowConfig {
  id: string;
  source_id: string;
  account_id: string;
  mode: 'fixed' | 'ratio' | 'multiplier';
  fixed_amount: number;
  ratio_pct: number;
  multiplier: number;
  max_single_amount: number;
  max_daily_follows: number;
  sync_sl_tp: boolean;
  is_active: boolean;
  created_at: string;
}

// --- 跨交易所套利 ---
export interface ArbitrageOpportunity {
  id: string;
  symbol: string;
  buy_exchange: string;
  sell_exchange: string;
  buy_price: number;
  sell_price: number;
  spread_pct: number;
  estimated_profit: number;
  detected_at: string;
  status: 'active' | 'expired' | 'executed';
}

export interface SpreadHistory {
  symbol: string;
  exchange_a: string;
  exchange_b: string;
  timestamps: string[];
  spreads: number[];
}

// --- API开放平台 ---
export interface OpenApiKey {
  id: string;
  name: string;
  key_prefix: string;
  permissions: string[];
  ip_whitelist: string[];
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
  expires_at: string | null;
}

// --- 高级策略模板 ---
export interface MartingaleConfig {
  base_amount: number;
  multiplier: number;
  max_layers: number;
  take_profit_pct: number;
  stop_loss_pct: number;
}

export interface DCAConfig {
  symbol: string;
  amount: number;
  interval: 'daily' | 'weekly' | 'monthly';
  smart_dca: boolean;
  low_valuation_multiplier: number;
}

// --- AI助手 ---
export interface AIChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp?: number;
}

export interface AIChatRequest {
  message: string;
  history?: AIChatMessage[];
  context_data?: Record<string, unknown>;
}

export interface AIStrategyGenerateRequest {
  description: string;
}

export interface AIStrategyOptimizeRequest {
  code: string;
  performance_data?: Record<string, unknown>;
}

// --- 文档中心 ---
export interface DocCategory {
  id: string;
  name: string;
  icon: string;
  order: number;
  article_count: number;
}

export interface DocArticle {
  id: string;
  title: string;
  category: string;
  tags: string[];
  content?: string;
  category_name?: string;
  snippet?: string;
}

// --- 新手引导 ---
export interface GuideStep {
  id: string;
  title: string;
  description: string;
  target: string;
  placement: string;
  order: number;
}

export interface ShortcutKey {
  key: string;
  description: string;
}
