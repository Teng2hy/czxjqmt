'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography,
  App, Row, Col, Statistic, Descriptions, Drawer, Tabs, Spin,
} from 'antd';
import {
  LineChartOutlined, ReloadOutlined, EyeOutlined,
  ArrowUpOutlined, ArrowDownOutlined, ExperimentOutlined,
} from '@ant-design/icons';
import ReactEChartsCore from 'echarts-for-react/lib/core';
import * as echarts from 'echarts/core';
import { LineChart, BarChart, PieChart } from 'echarts/charts';
import {
  GridComponent, TooltipComponent, LegendComponent, DataZoomComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import type { BacktestResult, BacktestDetail, ParamOptimizeRequest, ParamOptimizeResult, StrategyType } from '@/types';
import { get, post } from '@/lib/api-client';

echarts.use([LineChart, BarChart, PieChart, GridComponent, TooltipComponent, LegendComponent, DataZoomComponent, CanvasRenderer]);

const { Title, Text } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  pending: { color: 'default', text: '等待中' },
  running: { color: 'processing', text: '执行中' },
  completed: { color: 'green', text: '已完成' },
  failed: { color: 'red', text: '失败' },
};

const strategyOptions: { value: StrategyType; label: string }[] = [
  { value: 'grid', label: '网格策略' },
  { value: 'macd', label: 'MACD策略' },
  { value: 'rsi', label: 'RSI策略' },
  { value: 'bollinger', label: '布林带策略' },
  { value: 'ma_cross', label: '均线交叉' },
  { value: 'trend_pullback_vwap_atr', label: '趋势回踩VWAP ATR' },
];

export default function BacktestPage() {
  const { message } = App.useApp();
  const [results, setResults] = useState<BacktestResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [selectedResult, setSelectedResult] = useState<BacktestDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [optimizeOpen, setOptimizeOpen] = useState(false);
  const [optimizing, setOptimizing] = useState(false);
  const [optimizeResult, setOptimizeResult] = useState<ParamOptimizeResult | null>(null);
  const [form] = Form.useForm();
  const [optForm] = Form.useForm();

  const fetchResults = useCallback(async () => {
    setLoading(true);
    const res = await get<BacktestResult[]>('/backtest');
    if (res.success && res.data) {
      setResults(Array.isArray(res.data) ? res.data : []);
    }
    setLoading(false);
  }, []);

  useEffect(() => { fetchResults(); }, [fetchResults]);

  const handleRunBacktest = async () => {
    const values = await form.validateFields();
    setRunning(true);
    try {
      const res = await post<BacktestResult>('/backtest', {
        ...values,
        initial_capital: Number(values.initial_capital),
      });
      if (res.success) {
        message.success('回测执行完成');
        setModalOpen(false);
        form.resetFields();
        fetchResults();
      } else {
        message.error(res.error || '回测失败');
      }
    } finally {
      setRunning(false);
    }
  };

  const showDetail = async (record: BacktestResult) => {
    setDetailOpen(true);
    setDetailLoading(true);
    try {
      const res = await get<BacktestDetail>(`/backtest/${record.id}`);
      if (res.success && res.data) {
        setSelectedResult(res.data);
      } else {
        setSelectedResult({ ...record, sortino_ratio: null, calmar_ratio: null, avg_profit: null, avg_loss: null, max_consecutive_wins: null, max_consecutive_losses: null, equity_curve: null, drawdown_curve: null, daily_pnl: null, pnl_distribution: null } as BacktestDetail);
      }
    } catch {
      setSelectedResult({ ...record, sortino_ratio: null, calmar_ratio: null, avg_profit: null, avg_loss: null, max_consecutive_wins: null, max_consecutive_losses: null, equity_curve: null, drawdown_curve: null, daily_pnl: null, pnl_distribution: null } as BacktestDetail);
    }
    setDetailLoading(false);
  };

  const handleOptimize = async () => {
    const values = await optForm.validateFields();
    setOptimizing(true);
    try {
      const paramRanges: Record<string, number[]> = {};
      Object.entries(values.param_ranges || {}).forEach(([key, val]) => {
        if (Array.isArray(val) && val.length === 3) {
          const [start, end, step] = val.map(Number);
          const arr: number[] = [];
          for (let v = start; v <= end; v += step) arr.push(v);
          paramRanges[key] = arr;
        }
      });
      const res = await post<ParamOptimizeResult>('/backtest/optimize', {
        ...values,
        param_ranges: paramRanges,
        initial_capital: Number(values.initial_capital),
      });
      if (res.success && res.data) {
        setOptimizeResult(res.data);
        message.success('参数优化完成');
      } else {
        message.error(res.error || '参数优化失败');
      }
    } finally {
      setOptimizing(false);
    }
  };

  const columns = [
    {
      title: '交易对', dataIndex: 'symbol', key: 'symbol', width: 120,
      render: (v: string) => <Tag color="cyan">{v}</Tag>,
    },
    { title: '周期', dataIndex: 'timeframe', key: 'timeframe', width: 80 },
    {
      title: '收益率', dataIndex: 'total_return', key: 'total_return', width: 110,
      render: (v: number | null) => {
        const val = Number(v || 0);
        return (
          <span style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f' }}>
            {val >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />} {(val * 100).toFixed(2)}%
          </span>
        );
      },
    },
    {
      title: '最大回撤', dataIndex: 'max_drawdown', key: 'max_drawdown', width: 110,
      render: (v: number | null) => <span style={{ color: '#ff4d4f' }}>{((Number(v || 0)) * 100).toFixed(2)}%</span>,
    },
    {
      title: '胜率', dataIndex: 'win_rate', key: 'win_rate', width: 80,
      render: (v: number | null) => `${((Number(v || 0)) * 100).toFixed(1)}%`,
    },
    {
      title: '盈亏比', dataIndex: 'profit_factor', key: 'profit_factor', width: 80,
      render: (v: number | null) => Number(v || 0).toFixed(2),
    },
    {
      title: 'Sharpe', dataIndex: 'sharpe_ratio', key: 'sharpe_ratio', width: 80,
      render: (v: number | null) => Number(v || 0).toFixed(2),
    },
    {
      title: '交易次数', dataIndex: 'total_trades', key: 'total_trades', width: 90,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Tag color={s.color}>{s.text}</Tag>;
      },
    },
    {
      title: '操作', key: 'action', width: 80, fixed: 'right' as const,
      render: (_: unknown, record: BacktestResult) => (
        <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => showDetail(record)}>
          详情
        </Button>
      ),
    },
  ];

  const equityChartOption = selectedResult?.equity_curve ? {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' as const },
    grid: { left: 60, right: 20, top: 30, bottom: 40 },
    xAxis: { type: 'category' as const, data: selectedResult.equity_curve.map((_, i) => i), axisLabel: { color: '#8c8c8c' } },
    yAxis: { type: 'value' as const, axisLabel: { color: '#8c8c8c' }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
    series: [{
      data: selectedResult.equity_curve, type: 'line', smooth: true, lineStyle: { color: '#1677ff', width: 2 },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: 'rgba(22,119,255,0.3)' }, { offset: 1, color: 'rgba(22,119,255,0.02)' },
      ]) },
    }],
  } : null;

  const drawdownChartOption = selectedResult?.drawdown_curve ? {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' as const },
    grid: { left: 60, right: 20, top: 30, bottom: 40 },
    xAxis: { type: 'category' as const, data: selectedResult.drawdown_curve.map((_, i) => i), axisLabel: { color: '#8c8c8c' } },
    yAxis: { type: 'value' as const, axisLabel: { color: '#8c8c8c', formatter: (v: number) => `${(v * 100).toFixed(1)}%` }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
    series: [{
      data: selectedResult.drawdown_curve, type: 'line', lineStyle: { color: '#ff4d4f', width: 1.5 },
      areaStyle: { color: 'rgba(255,77,79,0.15)' },
    }],
  } : null;

  const dailyPnlOption = selectedResult?.daily_pnl ? {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' as const },
    grid: { left: 60, right: 20, top: 30, bottom: 40 },
    xAxis: { type: 'category' as const, data: selectedResult.daily_pnl.map((_, i) => i), axisLabel: { color: '#8c8c8c' } },
    yAxis: { type: 'value' as const, axisLabel: { color: '#8c8c8c' }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
    series: [{
      data: selectedResult.daily_pnl.map(v => ({
        value: v,
        itemStyle: { color: v >= 0 ? '#52c41a' : '#ff4d4f' },
      })), type: 'bar',
    }],
  } : null;

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>回测系统</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchResults}>刷新</Button>
          <Button icon={<ExperimentOutlined />} onClick={() => setOptimizeOpen(true)}>参数优化</Button>
          <Button type="primary" icon={<LineChartOutlined />} onClick={() => setModalOpen(true)}>
            执行回测
          </Button>
        </Space>
      </div>

      {results.length > 0 && (
        <Row gutter={16} style={{ marginBottom: 16 }}>
          <Col span={6}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
              <Statistic title="回测总数" value={results.length} suffix="次" />
            </Card>
          </Col>
          <Col span={6}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
              <Statistic
                title="最佳收益"
                value={Math.max(...results.map(r => Number(r.total_return || 0))) * 100}
                precision={2}
                suffix="%"
                styles={{ content: { color: '#52c41a' } }}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
              <Statistic
                title="平均胜率"
                value={results.reduce((s, r) => s + Number(r.win_rate || 0), 0) / results.length * 100}
                precision={1}
                suffix="%"
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
              <Statistic
                title="平均Sharpe"
                value={results.reduce((s, r) => s + Number(r.sharpe_ratio || 0), 0) / results.length}
                precision={2}
              />
            </Card>
          </Col>
        </Row>
      )}

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Table
          dataSource={results}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10 }}
          scroll={{ x: 1200 }}
          locale={{ emptyText: <Text type="secondary">暂无回测记录，点击"执行回测"开始</Text> }}
        />
      </Card>

      {/* 执行回测弹窗 */}
      <Modal
        title="执行回测"
        open={modalOpen}
        onOk={handleRunBacktest}
        onCancel={() => setModalOpen(false)}
        okText="开始回测"
        confirmLoading={running}
        width={560}
      >
        <Form form={form} layout="vertical" initialValues={{ timeframe: '1h', initial_capital: 10000 }}>
          <Form.Item name="strategy_id" label="策略ID" rules={[{ required: true, message: '请输入策略ID' }]}>
            <Input placeholder="输入策略ID" />
          </Form.Item>
          <Form.Item name="symbol" label="交易对" rules={[{ required: true, message: '请选择交易对' }]}>
            <Select placeholder="选择交易对">
              <Select.Option value="BTC/USDT">BTC/USDT</Select.Option>
              <Select.Option value="ETH/USDT">ETH/USDT</Select.Option>
              <Select.Option value="SOL/USDT">SOL/USDT</Select.Option>
              <Select.Option value="BNB/USDT">BNB/USDT</Select.Option>
            </Select>
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="timeframe" label="K线周期" rules={[{ required: true }]}>
                <Select placeholder="选择周期">
                  <Select.Option value="5m">5分钟</Select.Option>
                  <Select.Option value="15m">15分钟</Select.Option>
                  <Select.Option value="1h">1小时</Select.Option>
                  <Select.Option value="4h">4小时</Select.Option>
                  <Select.Option value="1d">1天</Select.Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="initial_capital" label="初始资金 ($)" rules={[{ required: true, message: '请输入初始资金' }]}>
                <Input type="number" placeholder="例如: 10000" min={1} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="start_date" label="开始日期" rules={[{ required: true, message: '请选择开始日期' }]}>
                <Input type="date" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_date" label="结束日期" rules={[{ required: true, message: '请选择结束日期' }]}>
                <Input type="date" />
              </Form.Item>
            </Col>
          </Row>
        </Form>
      </Modal>

      {/* 回测详情抽屉 */}
      <Drawer
        title="回测详情"
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        size="large"
      >
        {detailLoading ? (
          <div style={{ textAlign: 'center', padding: 40 }}><Spin /></div>
        ) : selectedResult && (
          <div>
            <Row gutter={12} style={{ marginBottom: 20 }}>
              <Col span={6}>
                <Statistic title="总收益率" value={(Number(selectedResult.total_return || 0) * 100)} precision={2} suffix="%" styles={{ content: { color: Number(selectedResult.total_return || 0) >= 0 ? '#52c41a' : '#ff4d4f' } }} />
              </Col>
              <Col span={6}>
                <Statistic title="最大回撤" value={(Number(selectedResult.max_drawdown || 0) * 100)} precision={2} suffix="%" styles={{ content: { color: '#ff4d4f' } }} />
              </Col>
              <Col span={6}>
                <Statistic title="胜率" value={(Number(selectedResult.win_rate || 0) * 100)} precision={1} suffix="%" />
              </Col>
              <Col span={6}>
                <Statistic title="盈亏比" value={Number(selectedResult.profit_factor || 0)} precision={2} />
              </Col>
            </Row>
            <Row gutter={12} style={{ marginBottom: 20 }}>
              <Col span={6}>
                <Statistic title="Sharpe" value={Number(selectedResult.sharpe_ratio || 0)} precision={2} />
              </Col>
              <Col span={6}>
                <Statistic title="Sortino" value={Number(selectedResult.sortino_ratio || 0)} precision={2} />
              </Col>
              <Col span={6}>
                <Statistic title="Calmar" value={Number(selectedResult.calmar_ratio || 0)} precision={2} />
              </Col>
              <Col span={6}>
                <Statistic title="交易次数" value={Number(selectedResult.total_trades || 0)} />
              </Col>
            </Row>
            <Row gutter={12} style={{ marginBottom: 20 }}>
              <Col span={6}>
                <Statistic title="平均盈利" value={Number(selectedResult.avg_profit || 0)} precision={2} prefix="$" styles={{ content: { color: '#52c41a' } }} />
              </Col>
              <Col span={6}>
                <Statistic title="平均亏损" value={Number(selectedResult.avg_loss || 0)} precision={2} prefix="$" styles={{ content: { color: '#ff4d4f' } }} />
              </Col>
              <Col span={6}>
                <Statistic title="最大连赢" value={Number(selectedResult.max_consecutive_wins || 0)} suffix="次" />
              </Col>
              <Col span={6}>
                <Statistic title="最大连亏" value={Number(selectedResult.max_consecutive_losses || 0)} suffix="次" styles={{ content: { color: '#ff4d4f' } }} />
              </Col>
            </Row>

            <Tabs
              items={[
                { key: 'equity', label: '净值曲线', children: equityChartOption ? <ReactEChartsCore echarts={echarts} option={equityChartOption} style={{ height: 300 }} /> : <Text type="secondary">暂无数据</Text> },
                { key: 'drawdown', label: '回撤曲线', children: drawdownChartOption ? <ReactEChartsCore echarts={echarts} option={drawdownChartOption} style={{ height: 300 }} /> : <Text type="secondary">暂无数据</Text> },
                { key: 'daily', label: '每日盈亏', children: dailyPnlOption ? <ReactEChartsCore echarts={echarts} option={dailyPnlOption} style={{ height: 300 }} /> : <Text type="secondary">暂无数据</Text> },
                { key: 'info', label: '基本信息', children: (
                  <Descriptions column={2} bordered size="small" labelStyle={{ color: '#8c8c8c' }}>
                    <Descriptions.Item label="交易对">{selectedResult.symbol}</Descriptions.Item>
                    <Descriptions.Item label="周期">{selectedResult.timeframe}</Descriptions.Item>
                    <Descriptions.Item label="初始资金">${Number(selectedResult.initial_capital || 0).toLocaleString()}</Descriptions.Item>
                    <Descriptions.Item label="最终资金">${Number(selectedResult.final_capital || 0).toLocaleString()}</Descriptions.Item>
                    <Descriptions.Item label="开始日期">{selectedResult.start_date}</Descriptions.Item>
                    <Descriptions.Item label="结束日期">{selectedResult.end_date}</Descriptions.Item>
                    <Descriptions.Item label="参数" span={2}>{selectedResult.params_json ? JSON.stringify(selectedResult.params_json) : '-'}</Descriptions.Item>
                  </Descriptions>
                )},
              ]}
            />
          </div>
        )}
      </Drawer>

      {/* 参数优化弹窗 */}
      <Modal
        title="参数优化"
        open={optimizeOpen}
        onCancel={() => { setOptimizeOpen(false); setOptimizeResult(null); }}
        footer={optimizeResult ? [
          <Button key="close" onClick={() => { setOptimizeOpen(false); setOptimizeResult(null); }}>关闭</Button>,
        ] : [
          <Button key="cancel" onClick={() => setOptimizeOpen(false)}>取消</Button>,
          <Button key="ok" type="primary" loading={optimizing} onClick={handleOptimize}>开始优化</Button>,
        ]}
        width={800}
      >
        {optimizeResult ? (
          <div>
            <Row gutter={16} style={{ marginBottom: 16 }}>
              <Col span={8}>
                <Statistic title="优化目标" value={optimizeResult.optimize_target} />
              </Col>
              <Col span={8}>
                <Statistic title="最佳得分" value={optimizeResult.best_score} precision={4} />
              </Col>
              <Col span={8}>
                <Statistic title="组合数" value={optimizeResult.total_combinations} />
              </Col>
            </Row>
            <Card size="small" title="最佳参数" style={{ marginBottom: 16, background: '#0d1b2a' }}>
              <pre style={{ color: '#52c41a', margin: 0 }}>{JSON.stringify(optimizeResult.best_params, null, 2)}</pre>
            </Card>
            <Table
              dataSource={optimizeResult.results.map((r, i) => ({ ...r, key: i }))}
              columns={[
                { title: '参数', dataIndex: 'params', render: (v: Record<string, unknown>) => JSON.stringify(v) },
                { title: '收益率', dataIndex: 'total_return', render: (v: number) => `${(v * 100).toFixed(2)}%` },
                { title: 'Sharpe', dataIndex: 'sharpe_ratio', render: (v: number | null) => (v ?? 0).toFixed(2) },
                { title: '胜率', dataIndex: 'win_rate', render: (v: number) => `${(v * 100).toFixed(1)}%` },
                { title: '回撤', dataIndex: 'max_drawdown', render: (v: number) => `${(v * 100).toFixed(2)}%` },
                { title: '交易数', dataIndex: 'total_trades' },
              ]}
              pagination={{ pageSize: 10 }}
              scroll={{ x: 900 }}
              size="small"
            />
          </div>
        ) : (
          <Form form={optForm} layout="vertical" initialValues={{ timeframe: '1h', initial_capital: 10000, optimize_target: 'sharpe_ratio' }}>
            <Form.Item name="strategy_type" label="策略类型" rules={[{ required: true }]}>
              <Select options={strategyOptions} placeholder="选择策略类型" />
            </Form.Item>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item name="symbol" label="交易对" rules={[{ required: true }]}>
                  <Select placeholder="选择交易对">
                    <Select.Option value="BTC/USDT">BTC/USDT</Select.Option>
                    <Select.Option value="ETH/USDT">ETH/USDT</Select.Option>
                  </Select>
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="timeframe" label="K线周期" rules={[{ required: true }]}>
                  <Select>
                    <Select.Option value="1h">1小时</Select.Option>
                    <Select.Option value="4h">4小时</Select.Option>
                    <Select.Option value="1d">1天</Select.Option>
                  </Select>
                </Form.Item>
              </Col>
            </Row>
            <Row gutter={16}>
              <Col span={8}>
                <Form.Item name="start_date" label="开始日期" rules={[{ required: true }]}>
                  <Input type="date" />
                </Form.Item>
              </Col>
              <Col span={8}>
                <Form.Item name="end_date" label="结束日期" rules={[{ required: true }]}>
                  <Input type="date" />
                </Form.Item>
              </Col>
              <Col span={8}>
                <Form.Item name="initial_capital" label="初始资金" rules={[{ required: true }]}>
                  <Input type="number" min={1} />
                </Form.Item>
              </Col>
            </Row>
            <Form.Item name="optimize_target" label="优化目标" rules={[{ required: true }]}>
              <Select>
                <Select.Option value="total_return">收益率</Select.Option>
                <Select.Option value="sharpe_ratio">夏普比率</Select.Option>
                <Select.Option value="win_rate">胜率</Select.Option>
              </Select>
            </Form.Item>
            <Form.Item name="base_params" label="基础参数 (JSON)">
              <Input.TextArea rows={3} placeholder='{"fastPeriod": 12, "slowPeriod": 26}' />
            </Form.Item>
            <Form.Item name="param_ranges" label="参数范围 (JSON, 格式: {key: [start, end, step]})">
              <Input.TextArea rows={3} placeholder='{"fastPeriod": [5, 20, 5], "slowPeriod": [20, 50, 10]}' />
            </Form.Item>
          </Form>
        )}
      </Modal>
    </div>
  );
}
