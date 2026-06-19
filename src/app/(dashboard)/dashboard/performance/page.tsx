'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Row, Col, Statistic, Table, Tag, Spin, Select, DatePicker, Tabs } from 'antd';
import {
  TrophyOutlined,
  WarningOutlined,
  RiseOutlined,
  FallOutlined,
  BarChartOutlined,
  LineChartOutlined,
} from '@ant-design/icons';
import { PageWrapper } from '@/components/PageWrapper';
import { useTheme, useUpDownColors } from '@/components/ThemeProvider';
import ReactEChartsCore from 'echarts-for-react/lib/core';
import * as echarts from 'echarts/core';
import { LineChart, BarChart as EBarChart, HeatmapChart } from 'echarts/charts';
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([LineChart, EBarChart, HeatmapChart, GridComponent, TooltipComponent, LegendComponent, VisualMapComponent, CanvasRenderer]);

const { RangePicker } = DatePicker;

interface PerformanceData {
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  profit_factor: number | null;
  avg_profit: number;
  avg_loss: number;
  pnl_ratio: number | null;
  gross_profit: number;
  gross_loss: number;
  max_drawdown_pct: number;
  max_drawdown_duration_days: number;
  max_consecutive_wins: number;
  max_consecutive_losses: number;
  daily_volatility: number;
  annualized_volatility: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  calmar_ratio: number;
  var_95: number;
  equity_curve: { date: string; pnl: number }[];
  daily_pnl: { date: string; pnl: number }[];
  monthly_returns: Record<string, number>;
  pnl_distribution: { range: string; low: number; high: number; count: number }[];
  by_symbol: { symbol: string; trades: number; buy_count: number; sell_count: number; total_volume: number; total_fees: number }[];
  by_strategy: { strategy_id: string; strategy_name: string; trades: number; total_volume: number; total_fees: number }[];
}

interface StrategyContribution {
  strategy_id: string;
  strategy_name: string;
  strategy_type: string;
  is_active: boolean;
  status: string;
  trade_count: number;
  total_fees: number;
  contribution_pct: number;
}

export default function PerformancePage() {
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';
  const { upColor, downColor } = useUpDownColors();

  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<PerformanceData | null>(null);
  const [contributions, setContributions] = useState<StrategyContribution[]>([]);
  const [accountId, setAccountId] = useState<string | undefined>(undefined);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (accountId) params.set('account_id', accountId);
      const [perfRes, contribRes] = await Promise.all([
        fetch(`/api/performance/portfolio?${params}`),
        fetch(`/api/performance/strategy-contribution?${params}`),
      ]);
      const perfJson = await perfRes.json();
      const contribJson = await contribRes.json();
      if (perfJson.success) setData(perfJson.data);
      if (contribJson.success) setContributions(contribJson.data);
    } catch (e) {
      console.error('Failed to fetch performance data', e);
    } finally {
      setLoading(false);
    }
  }, [accountId]);

  useEffect(() => { fetchData(); }, [fetchData]);

  const textColor = isDark ? '#e0e0e0' : '#333';
  const subTextColor = isDark ? '#8c8c8c' : '#666';
  const cardBg = isDark ? '#0d1b2a' : '#fff';

  // Equity curve chart option
  const equityCurveOption = data && data.equity_curve.length > 0 ? {
    backgroundColor: 'transparent',
    textStyle: { color: textColor },
    grid: { left: 60, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: data.equity_curve.map(d => d.date), axisLabel: { color: subTextColor, fontSize: 10 } },
    yAxis: { type: 'value', axisLabel: { color: subTextColor }, splitLine: { lineStyle: { color: isDark ? 'rgba(255,255,255,0.06)' : '#f0f0f0' } } },
    tooltip: { trigger: 'axis' },
    series: [{
      type: 'line', data: data.equity_curve.map((d, i) => {
        let cumulative = 0;
        for (let j = 0; j <= i; j++) cumulative += data.equity_curve[j].pnl;
        return round(cumulative, 4);
      }),
      smooth: true,
      lineStyle: { color: '#1677ff', width: 2 },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: 'rgba(22,119,255,0.3)' },
        { offset: 1, color: 'rgba(22,119,255,0.02)' },
      ]) },
      itemStyle: { color: '#1677ff' },
    }],
  } : null;

  // Daily PnL bar chart
  const dailyPnlOption = data && data.daily_pnl.length > 0 ? {
    backgroundColor: 'transparent',
    textStyle: { color: textColor },
    grid: { left: 60, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: data.daily_pnl.map(d => d.date), axisLabel: { color: subTextColor, fontSize: 10, rotate: 45 } },
    yAxis: { type: 'value', axisLabel: { color: subTextColor }, splitLine: { lineStyle: { color: isDark ? 'rgba(255,255,255,0.06)' : '#f0f0f0' } } },
    tooltip: { trigger: 'axis' },
    series: [{
      type: 'bar',
      data: data.daily_pnl.map(d => ({
        value: d.pnl,
        itemStyle: { color: d.pnl >= 0 ? upColor : downColor },
      })),
      barMaxWidth: 20,
    }],
  } : null;

  // Monthly returns heatmap
  const monthlyReturnsOption = data && Object.keys(data.monthly_returns).length > 0 ? (() => {
    const months = Object.keys(data.monthly_returns);
    const values = Object.values(data.monthly_returns);
    const maxAbs = Math.max(...values.map(Math.abs), 1);
    return {
      backgroundColor: 'transparent',
      textStyle: { color: textColor },
      grid: { left: 80, right: 40, top: 10, bottom: 30 },
      xAxis: { type: 'category', data: months.map(m => m.slice(0, 7)), axisLabel: { color: subTextColor, fontSize: 10, rotate: 45 } },
      yAxis: { type: 'category', data: ['收益'], axisLabel: { color: subTextColor } },
      visualMap: {
        min: -maxAbs, max: maxAbs,
        calculable: true,
        orient: 'horizontal', left: 'center', bottom: 0,
        inRange: { color: [downColor, '#1a1a2e', upColor] },
        textStyle: { color: subTextColor },
        show: false,
      },
      tooltip: { trigger: 'item', formatter: (p: { data: (string | number)[] }) => `${p.data[0]}: ${Number(p.data[2]).toFixed(4)}` },
      series: [{
        type: 'heatmap',
        data: months.map((m, i) => [m.slice(0, 7), '收益', values[i]]),
        label: { show: true, color: textColor, formatter: (p: { data: (string | number)[] }) => Number(p.data[2]).toFixed(2) },
      }],
    };
  })() : null;

  // PnL distribution bar chart
  const pnlDistOption = data && data.pnl_distribution.length > 0 ? {
    backgroundColor: 'transparent',
    textStyle: { color: textColor },
    grid: { left: 60, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: data.pnl_distribution.map(d => d.range), axisLabel: { color: subTextColor, fontSize: 9, rotate: 45 } },
    yAxis: { type: 'value', axisLabel: { color: subTextColor }, splitLine: { lineStyle: { color: isDark ? 'rgba(255,255,255,0.06)' : '#f0f0f0' } } },
    tooltip: { trigger: 'axis' },
    series: [{
      type: 'bar',
      data: data.pnl_distribution.map(d => ({
        value: d.count,
        itemStyle: { color: d.low >= 0 ? upColor : downColor },
      })),
      barMaxWidth: 30,
    }],
  } : null;

  if (loading) {
    return (
      <PageWrapper>
        <div style={{ display: 'flex', justifyContent: 'center', padding: 80 }}>
          <Spin size="large" />
        </div>
      </PageWrapper>
    );
  }

  if (!data) {
    return (
      <PageWrapper>
        <Card style={{ background: cardBg }}>
          <div style={{ textAlign: 'center', padding: 40, color: subTextColor }}>
            暂无绩效数据，完成交易后将自动生成分析报告
          </div>
        </Card>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ color: textColor, margin: 0 }}>绩效归因分析</h2>
        <Select
          placeholder="选择账户"
          allowClear
          style={{ width: 200 }}
          onChange={(v) => setAccountId(v)}
          options={[{ label: '全部账户', value: '' }]}
        />
      </div>

      {/* Core metrics */}
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={12} sm={8} md={6} lg={4}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="总交易次数" value={data.total_trades} prefix={<BarChartOutlined />}
              styles={{ content: { color: textColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6} lg={4}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="胜率" value={data.win_rate} suffix="%" prefix={<TrophyOutlined />}
              styles={{ content: { color: data.win_rate > 50 ? upColor : downColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6} lg={4}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="盈亏比" value={data.pnl_ratio ?? '-'} prefix={data.pnl_ratio && data.pnl_ratio > 1 ? <RiseOutlined /> : <FallOutlined />}
              styles={{ content: { color: (data.pnl_ratio ?? 0) > 1 ? upColor : downColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6} lg={4}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="最大回撤" value={data.max_drawdown_pct} suffix="%" prefix={<WarningOutlined />}
              styles={{ content: { color: downColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6} lg={4}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="夏普比率" value={data.sharpe_ratio} precision={2}
              styles={{ content: { color: data.sharpe_ratio > 1 ? upColor : textColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6} lg={4}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="Sortino比率" value={data.sortino_ratio} precision={2}
              styles={{ content: { color: data.sortino_ratio > 1 ? upColor : textColor } }} />
          </Card>
        </Col>
      </Row>

      {/* Risk metrics row */}
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={12} sm={8} md={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="Calmar比率" value={data.calmar_ratio} precision={2}
              styles={{ content: { color: textColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="VaR(95%)" value={data.var_95} precision={4}
              styles={{ content: { color: data.var_95 < 0 ? downColor : textColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="年化波动率" value={data.annualized_volatility} precision={4}
              styles={{ content: { color: textColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={8} md={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="利润因子" value={data.profit_factor ?? '-'} precision={2}
              styles={{ content: { color: (data.profit_factor ?? 0) > 1 ? upColor : downColor } }} />
          </Card>
        </Col>
      </Row>

      {/* Charts */}
      <Tabs
        defaultActiveKey="equity"
        items={[
          {
            key: 'equity',
            label: '净值曲线',
            children: equityCurveOption ? (
              <Card style={{ background: cardBg }}>
                <ReactEChartsCore echarts={echarts} option={equityCurveOption} style={{ height: 350 }} />
              </Card>
            ) : <Card style={{ background: cardBg }}><div style={{ textAlign: 'center', padding: 40, color: subTextColor }}>暂无数据</div></Card>,
          },
          {
            key: 'daily_pnl',
            label: '每日盈亏',
            children: dailyPnlOption ? (
              <Card style={{ background: cardBg }}>
                <ReactEChartsCore echarts={echarts} option={dailyPnlOption} style={{ height: 350 }} />
              </Card>
            ) : <Card style={{ background: cardBg }}><div style={{ textAlign: 'center', padding: 40, color: subTextColor }}>暂无数据</div></Card>,
          },
          {
            key: 'monthly',
            label: '月度收益',
            children: monthlyReturnsOption ? (
              <Card style={{ background: cardBg }}>
                <ReactEChartsCore echarts={echarts} option={monthlyReturnsOption} style={{ height: 200 }} />
              </Card>
            ) : <Card style={{ background: cardBg }}><div style={{ textAlign: 'center', padding: 40, color: subTextColor }}>暂无数据</div></Card>,
          },
          {
            key: 'distribution',
            label: '盈亏分布',
            children: pnlDistOption ? (
              <Card style={{ background: cardBg }}>
                <ReactEChartsCore echarts={echarts} option={pnlDistOption} style={{ height: 350 }} />
              </Card>
            ) : <Card style={{ background: cardBg }}><div style={{ textAlign: 'center', padding: 40, color: subTextColor }}>暂无数据</div></Card>,
          },
        ]}
      />

      {/* Strategy contribution table */}
      <Card title="策略贡献度" style={{ background: cardBg, marginTop: 16 }}>
        <Table
          dataSource={contributions}
          rowKey="strategy_id"
          size="small"
          pagination={false}
          columns={[
            { title: '策略名称', dataIndex: 'strategy_name', key: 'name' },
            { title: '类型', dataIndex: 'strategy_type', key: 'type' },
            { title: '状态', dataIndex: 'status', key: 'status', render: (s: string) => <Tag color={s === 'running' ? 'green' : s === 'paused' ? 'orange' : 'default'}>{s}</Tag> },
            { title: '交易次数', dataIndex: 'trade_count', key: 'trades', sorter: (a: StrategyContribution, b: StrategyContribution) => a.trade_count - b.trade_count },
            { title: '贡献度', dataIndex: 'contribution_pct', key: 'pct', render: (v: number) => `${v}%`, sorter: (a: StrategyContribution, b: StrategyContribution) => a.contribution_pct - b.contribution_pct },
            { title: '手续费', dataIndex: 'total_fees', key: 'fees', render: (v: number) => v.toFixed(4) },
          ]}
        />
      </Card>

      {/* By symbol table */}
      {data.by_symbol.length > 0 && (
        <Card title="交易对统计" style={{ background: cardBg, marginTop: 16 }}>
          <Table
            dataSource={data.by_symbol}
            rowKey="symbol"
            size="small"
            pagination={{ pageSize: 10 }}
            columns={[
              { title: '交易对', dataIndex: 'symbol', key: 'sym' },
              { title: '交易次数', dataIndex: 'trades', key: 'trades', sorter: (a: { trades: number }, b: { trades: number }) => a.trades - b.trades },
              { title: '买入', dataIndex: 'buy_count', key: 'buy' },
              { title: '卖出', dataIndex: 'sell_count', key: 'sell' },
              { title: '总成交量', dataIndex: 'total_volume', key: 'vol', render: (v: number) => v.toFixed(2) },
              { title: '手续费', dataIndex: 'total_fees', key: 'fees', render: (v: number) => v.toFixed(4) },
            ]}
          />
        </Card>
      )}
    </PageWrapper>
  );
}

function round(n: number, d: number): number {
  const f = 10 ** d;
  return Math.round(n * f) / f;
}
