'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Card, Tag, Spin, Button, Select, Tooltip, Typography } from 'antd';
import {
  FullscreenOutlined,
  FullscreenExitOutlined,
  ReloadOutlined,
  ArrowUpOutlined,
  ArrowDownOutlined,
  ExclamationCircleOutlined,
  CheckCircleOutlined,
  WarningOutlined,
  CloseCircleOutlined,
} from '@ant-design/icons';
import * as echarts from 'echarts';
import { get } from '@/lib/api-client';
import { useTickerSSE, type TickerData } from '@/hooks/useMarketWebSocket';

const { Text } = Typography;

// ---- Types ----
interface DashboardProData {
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

const SCREEN_SYMBOLS = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'DOGE/USDT', 'XRP/USDT', 'ADA/USDT'];

const valueColor = (val: number, up = '#52c41a', down = '#ff4d4f') => (val >= 0 ? up : down);
const riskColorMap: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
  low: { color: '#52c41a', icon: <CheckCircleOutlined />, label: '低风险' },
  medium: { color: '#faad14', icon: <WarningOutlined />, label: '中风险' },
  high: { color: '#ff7a45', icon: <ExclamationCircleOutlined />, label: '高风险' },
  critical: { color: '#ff4d4f', icon: <CloseCircleOutlined />, label: '严重' },
};

const cardStyle: React.CSSProperties = {
  background: '#0d1b2a',
  borderColor: 'rgba(255,255,255,0.06)',
  height: '100%',
};

// ---- ECharts hook ----
function useEChart(ref: React.RefObject<HTMLDivElement | null>, option: echarts.EChartsOption | null, theme = 'dark') {
  const chartRef = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    if (!chartRef.current) {
      chartRef.current = echarts.init(ref.current, theme);
    }
    if (option) {
      chartRef.current.setOption(option, true);
    }
  }, [ref, option, theme]);

  useEffect(() => {
    const handleResize = () => chartRef.current?.resize();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  return chartRef;
}

// ---- Component: Metric Card ----
function MetricCard({ label, value, prefix, suffix, color, icon }: {
  label: string; value: string | number; prefix?: React.ReactNode; suffix?: string;
  color?: string; icon?: React.ReactNode;
}) {
  return (
    <Card size="small" style={cardStyle} styles={{ body: { padding: '12px 16px' } }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ color: '#8c8c8c', fontSize: 12, marginBottom: 4 }}>{label}</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: color || '#e0e0e0', display: 'flex', alignItems: 'center', gap: 6 }}>
            {prefix}{typeof value === 'number' ? value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : value}{suffix && <span style={{ fontSize: 13, fontWeight: 400 }}>{suffix}</span>}
          </div>
        </div>
        {icon && <div style={{ fontSize: 28, opacity: 0.5, color: color || '#1677ff' }}>{icon}</div>}
      </div>
    </Card>
  );
}

// ---- Component: Ticker Grid ----
function TickerGrid({ tickers }: { tickers: Record<string, TickerData> }) {
  return (
    <Card
      title={<span style={{ color: '#e0e0e0', fontSize: 14 }}>实时行情矩阵</span>}
      size="small"
      style={{ ...cardStyle, marginBottom: 0 }}
      styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a', minHeight: 36, padding: '0 12px' } }}
    >
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
        {SCREEN_SYMBOLS.map((symbol) => {
          const t = tickers[symbol];
          if (!t) {
            return (
              <div key={symbol} style={{ padding: '8px 10px', background: '#0a1628', borderRadius: 4 }}>
                <div style={{ color: '#8c8c8c', fontSize: 11 }}>{symbol.replace('/USDT', '')}/USDT</div>
                <div style={{ color: '#5a5a5a', fontSize: 18, fontWeight: 700, marginTop: 2 }}>--</div>
              </div>
            );
          }
          const isUp = t.changePct >= 0;
          return (
            <div key={symbol} style={{ padding: '8px 10px', background: '#0a1628', borderRadius: 4 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: '#8c8c8c', fontSize: 11 }}>{symbol.replace('/USDT', '')}/USDT</span>
                <Tag color={isUp ? 'success' : 'error'} style={{ margin: 0, fontSize: 10, lineHeight: '16px', padding: '0 4px' }}>
                  {isUp ? '+' : ''}{t.changePct?.toFixed(2)}%
                </Tag>
              </div>
              <div style={{ fontSize: 18, fontWeight: 700, color: valueColor(t.changePct), marginTop: 2 }}>
                {t.last?.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
              <div style={{ color: '#5a5a5a', fontSize: 10, marginTop: 2 }}>
                H:{t.high?.toLocaleString()} L:{t.low?.toLocaleString()}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

// ---- Component: Equity Chart ----
function EquityChart({ data, drawdown }: { data: { date: string; equity: number; pnl: number }[]; drawdown: { date: string; drawdown: number }[] }) {
  const chartRef = useRef<HTMLDivElement>(null);

  const option: echarts.EChartsOption = data.length > 0 ? {
    backgroundColor: 'transparent',
    grid: { left: 60, right: 20, top: 30, bottom: 30 },
    tooltip: { trigger: 'axis', backgroundColor: '#1a2a3a', borderColor: '#2a3a4a', textStyle: { color: '#e0e0e0' } },
    legend: { data: ['净值', '回撤'], textStyle: { color: '#8c8c8c', fontSize: 11 }, right: 20, top: 4 },
    xAxis: { type: 'category', data: data.map(d => d.date), axisLine: { lineStyle: { color: '#2a3a4a' } }, axisLabel: { color: '#8c8c8c', fontSize: 10 } },
    yAxis: [
      { type: 'value', name: '净值', axisLine: { lineStyle: { color: '#2a3a4a' } }, axisLabel: { color: '#8c8c8c', fontSize: 10 }, splitLine: { lineStyle: { color: '#1a2a3a' } } },
      { type: 'value', name: '回撤%', axisLine: { lineStyle: { color: '#2a3a4a' } }, axisLabel: { color: '#8c8c8c', fontSize: 10 }, splitLine: { show: false } },
    ],
    series: [
      {
        name: '净值', type: 'line', data: data.map(d => d.equity), smooth: true,
        lineStyle: { color: '#1677ff', width: 2 }, itemStyle: { color: '#1677ff' },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(22,119,255,0.3)' }, { offset: 1, color: 'rgba(22,119,255,0)' }]) },
        symbol: 'none',
      },
      {
        name: '回撤', type: 'line', yAxisIndex: 1, data: drawdown.map(d => d.drawdown), smooth: true,
        lineStyle: { color: '#ff4d4f', width: 1.5 }, itemStyle: { color: '#ff4d4f' },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(255,77,79,0.15)' }, { offset: 1, color: 'rgba(255,77,79,0)' }]) },
        symbol: 'none',
      },
    ],
  } : { backgroundColor: 'transparent', title: { text: '暂无数据', left: 'center', top: 'center', textStyle: { color: '#5a5a5a' } } };

  useEChart(chartRef, option);

  return <div ref={chartRef} style={{ width: '100%', height: 240 }} />;
}

// ---- Component: Position Pie ----
function PositionPie({ data }: { data: { symbol: string; value: number; pct: number }[] }) {
  const chartRef = useRef<HTMLDivElement>(null);

  const option: echarts.EChartsOption = data.length > 0 ? {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'item', backgroundColor: '#1a2a3a', borderColor: '#2a3a4a', textStyle: { color: '#e0e0e0' } },
    series: [{
      type: 'pie', radius: ['40%', '70%'], center: ['50%', '50%'],
      data: data.map(d => ({ name: d.symbol, value: d.value })),
      label: { color: '#8c8c8c', fontSize: 11 },
      itemStyle: { borderColor: '#0d1b2a', borderWidth: 2 },
      emphasis: { label: { fontSize: 14, fontWeight: 'bold', color: '#e0e0e0' } },
    }],
    color: ['#1677ff', '#52c41a', '#faad14', '#ff4d4f', '#722ed1', '#13c2c2', '#eb2f96', '#fa8c16'],
  } : { backgroundColor: 'transparent', title: { text: '暂无持仓', left: 'center', top: 'center', textStyle: { color: '#5a5a5a' } } };

  useEChart(chartRef, option);

  return <div ref={chartRef} style={{ width: '100%', height: 220 }} />;
}

// ---- Component: PnL Bar ----
function PnlBarChart({ data }: { data: { range: string; count: number }[] }) {
  const chartRef = useRef<HTMLDivElement>(null);

  const option: echarts.EChartsOption = data.length > 0 ? {
    backgroundColor: 'transparent',
    grid: { left: 40, right: 10, top: 10, bottom: 30 },
    tooltip: { trigger: 'axis', backgroundColor: '#1a2a3a', borderColor: '#2a3a4a', textStyle: { color: '#e0e0e0' } },
    xAxis: { type: 'category', data: data.map(d => d.range.slice(5)), axisLine: { lineStyle: { color: '#2a3a4a' } }, axisLabel: { color: '#8c8c8c', fontSize: 9 } },
    yAxis: { type: 'value', axisLine: { lineStyle: { color: '#2a3a4a' } }, axisLabel: { color: '#8c8c8c', fontSize: 10 }, splitLine: { lineStyle: { color: '#1a2a3a' } } },
    series: [{
      type: 'bar', data: data.map(d => d.count), barWidth: '60%',
      itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#1677ff' }, { offset: 1, color: '#0a3d91' }]) },
    }],
  } : { backgroundColor: 'transparent', title: { text: '暂无数据', left: 'center', top: 'center', textStyle: { color: '#5a5a5a' } } };

  useEChart(chartRef, option);

  return <div ref={chartRef} style={{ width: '100%', height: 200 }} />;
}

// ---- Component: Alerts List ----
function AlertsList({ alerts }: { alerts: DashboardProData['recent_alerts'] }) {
  const severityMap: Record<string, { color: string; label: string }> = {
    critical: { color: '#ff4d4f', label: '严重' },
    warning: { color: '#faad14', label: '警告' },
    info: { color: '#1677ff', label: '信息' },
  };
  if (alerts.length === 0) {
    return <div style={{ color: '#5a5a5a', textAlign: 'center', padding: 24 }}>暂无告警</div>;
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 200, overflow: 'auto' }}>
      {alerts.map((a) => {
        const sev = severityMap[a.severity] || severityMap.info;
        return (
          <div key={a.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 8px', background: '#0a1628', borderRadius: 4 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Tag color={sev.color} style={{ margin: 0, fontSize: 10 }}>{sev.label}</Tag>
              <span style={{ color: '#e0e0e0', fontSize: 12 }}>{a.level}</span>
            </div>
            <span style={{ color: '#5a5a5a', fontSize: 11 }}>
              {a.created_at ? new Date(a.created_at).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''}
            </span>
          </div>
        );
      })}
    </div>
  );
}

// ---- Main Page ----
export default function ScreenPage() {
  const [data, setData] = useState<DashboardProData | null>(null);
  const [loading, setLoading] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [refreshInterval, setRefreshInterval] = useState(10); // seconds
  const containerRef = useRef<HTMLDivElement>(null);

  const { tickers } = useTickerSSE(SCREEN_SYMBOLS);

  const loadData = useCallback(async () => {
    try {
      const res = await get<DashboardProData>('/dashboard/pro');
      if (res.success && res.data) setData(res.data);
    } catch (err) {
      console.error('Failed to load dashboard pro:', err);
    }
    setLoading(false);
  }, []);

  // Auto refresh
  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, refreshInterval * 1000);
    return () => clearInterval(timer);
  }, [loadData, refreshInterval]);

  // Fullscreen
  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      containerRef.current?.requestFullscreen();
      setIsFullscreen(true);
    } else {
      document.exitFullscreen();
      setIsFullscreen(false);
    }
  }, []);

  useEffect(() => {
    const handler = () => setIsFullscreen(!!document.fullscreenElement);
    document.addEventListener('fullscreenchange', handler);
    return () => document.removeEventListener('fullscreenchange', handler);
  }, []);

  const riskInfo = riskColorMap[data?.risk_level || 'low'];

  return (
    <div ref={containerRef} style={{ minHeight: isFullscreen ? '100vh' : 'auto', background: '#0f1923' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, padding: isFullscreen ? '12px 24px' : 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <span style={{ color: '#e0e0e0', fontSize: 20, fontWeight: 700, letterSpacing: 2 }}>玄鲸量化 · 数据大屏</span>
          <Tag color={riskInfo.color} style={{ fontSize: 12 }}>
            {riskInfo.icon} {riskInfo.label}
          </Tag>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Text style={{ color: '#8c8c8c', fontSize: 12 }}>自动刷新</Text>
          <Select
            size="small"
            value={refreshInterval}
            onChange={setRefreshInterval}
            style={{ width: 90 }}
            options={[
              { value: 5, label: '5秒' },
              { value: 10, label: '10秒' },
              { value: 30, label: '30秒' },
              { value: 60, label: '60秒' },
            ]}
          />
          <Tooltip title="手动刷新">
            <Button icon={<ReloadOutlined />} size="small" onClick={loadData} />
          </Tooltip>
          <Tooltip title={isFullscreen ? '退出全屏' : '全屏模式'}>
            <Button
              icon={isFullscreen ? <FullscreenExitOutlined /> : <FullscreenOutlined />}
              size="small"
              onClick={toggleFullscreen}
            />
          </Tooltip>
        </div>
      </div>

      <Spin spinning={loading}>
        {/* Row 1: Core Metrics */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gap: 12, marginBottom: 16 }}>
          <MetricCard label="总资产净值" value={data?.total_equity ?? 0} prefix="$" color="#e0e0e0" />
          <MetricCard label="今日盈亏" value={data?.today_pnl ?? 0} prefix="$" color={valueColor(data?.today_pnl ?? 0)} icon={(data?.today_pnl ?? 0) >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />} />
          <MetricCard label="总收益率" value={data?.total_return_pct ?? 0} suffix="%" color={valueColor(data?.total_return_pct ?? 0)} />
          <MetricCard label="运行策略" value={data?.active_strategies ?? 0} color="#1677ff" />
          <MetricCard label="持仓数量" value={data?.open_positions ?? 0} color="#13c2c2" />
          <MetricCard label="今日交易" value={data?.today_trades ?? 0} color="#722ed1" />
          <MetricCard label="风险等级" value={riskInfo.label} color={riskInfo.color} icon={riskInfo.icon} />
        </div>

        {/* Row 2: Ticker Matrix + Equity Chart */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 12, marginBottom: 16 }}>
          <TickerGrid tickers={tickers} />
          <Card
            title={<span style={{ color: '#e0e0e0', fontSize: 14 }}>净值曲线 & 回撤</span>}
            size="small"
            style={cardStyle}
            styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a', minHeight: 36, padding: '0 12px' } }}
          >
            <EquityChart data={data?.equity_curve ?? []} drawdown={data?.drawdown_curve ?? []} />
          </Card>
        </div>

        {/* Row 3: Position Pie + PnL Bar + Alerts */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12 }}>
          <Card
            title={<span style={{ color: '#e0e0e0', fontSize: 14 }}>持仓分布</span>}
            size="small"
            style={cardStyle}
            styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a', minHeight: 36, padding: '0 12px' } }}
          >
            <PositionPie data={data?.position_distribution ?? []} />
          </Card>
          <Card
            title={<span style={{ color: '#e0e0e0', fontSize: 14 }}>交易分布</span>}
            size="small"
            style={cardStyle}
            styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a', minHeight: 36, padding: '0 12px' } }}
          >
            <PnlBarChart data={data?.pnl_distribution ?? []} />
          </Card>
          <Card
            title={<span style={{ color: '#e0e0e0', fontSize: 14 }}>最近告警</span>}
            size="small"
            style={cardStyle}
            styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a', minHeight: 36, padding: '0 12px' } }}
          >
            <AlertsList alerts={data?.recent_alerts ?? []} />
          </Card>
        </div>
      </Spin>
    </div>
  );
}
