/**
 * 格式化工具函数
 *
 * 统一数字、日期、货币格式化，避免各页面重复实现
 */

/** 格式化数字：保留指定小数位，去除尾零 */
export function formatNumber(value: number | string | null | undefined, decimals = 2): string {
  if (value == null) return '-';
  const num = typeof value === 'string' ? parseFloat(value) : value;
  if (Number.isNaN(num)) return '-';
  return num.toFixed(decimals).replace(/\.?0+$/, '') || '0';
}

/** 格式化百分比 */
export function formatPercent(value: number | null | undefined, decimals = 2): string {
  if (value == null) return '-';
  return `${value >= 0 ? '+' : ''}${value.toFixed(decimals)}%`;
}

/** 格式化货币（美元） */
export function formatUSD(value: number | null | undefined, decimals = 2): string {
  if (value == null) return '-';
  const absVal = Math.abs(value);
  const prefix = value < 0 ? '-' : '';
  if (absVal >= 1e9) return `${prefix}$${(absVal / 1e9).toFixed(decimals)}B`;
  if (absVal >= 1e6) return `${prefix}$${(absVal / 1e6).toFixed(decimals)}M`;
  if (absVal >= 1e3) return `${prefix}$${(absVal / 1e3).toFixed(decimals)}K`;
  return `${prefix}$${absVal.toFixed(decimals)}`;
}

/** 格式化盈亏（带颜色标记） */
export function formatPnl(value: number | null | undefined, decimals = 2): { text: string; sign: 'up' | 'down' | 'flat' } {
  if (value == null) return { text: '-', sign: 'flat' };
  const sign: 'up' | 'down' | 'flat' = value > 0 ? 'up' : value < 0 ? 'down' : 'flat';
  return { text: formatPercent(value, decimals), sign };
}

/** 格式化日期时间 */
export function formatDateTime(value: string | null | undefined, format: 'full' | 'date' | 'time' = 'full'): string {
  if (!value) return '-';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '-';
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  const h = String(d.getHours()).padStart(2, '0');
  const min = String(d.getMinutes()).padStart(2, '0');
  const s = String(d.getSeconds()).padStart(2, '0');
  switch (format) {
    case 'date': return `${y}-${m}-${day}`;
    case 'time': return `${h}:${min}:${s}`;
    default: return `${y}-${m}-${day} ${h}:${min}:${s}`;
  }
}

/** 相对时间（"3分钟前"） */
export function formatRelativeTime(value: string | null | undefined): string {
  if (!value) return '-';
  const d = new Date(value);
  const now = Date.now();
  const diff = now - d.getTime();
  if (diff < 0) return '刚刚';
  if (diff < 60_000) return '刚刚';
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)}分钟前`;
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)}小时前`;
  if (diff < 2_592_000_000) return `${Math.floor(diff / 86_400_000)}天前`;
  return formatDateTime(value, 'date');
}

/** 格式化交易对名称（BTC/USDT → BTC/USDT） */
export function formatSymbol(symbol: string | null | undefined): string {
  if (!symbol) return '-';
  return symbol.replace('_', '/').replace('-', '/');
}

/** 缩略ID（取前8位） */
export function formatShortId(id: string | null | undefined): string {
  if (!id) return '-';
  return id.length > 8 ? `${id.slice(0, 8)}...` : id;
}

/** 格式化大数字（1234567 → 1,234,567） */
export function formatCompact(value: number | null | undefined): string {
  if (value == null) return '-';
  return value.toLocaleString('en-US');
}
