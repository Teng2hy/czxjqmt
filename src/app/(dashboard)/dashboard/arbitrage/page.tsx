'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  Card, Table, Button, Tag, Space, Statistic, Row, Col, Tabs, Alert, Progress, App,
} from 'antd';
import {
  SwapOutlined, ReloadOutlined, ThunderboltOutlined, WarningOutlined,
} from '@ant-design/icons';
import { PageWrapper } from '@/components/PageWrapper';

interface ArbitrageOpportunity {
  id: string;
  symbol: string;
  buy_exchange: string;
  buy_price: number;
  sell_exchange: string;
  sell_price: number;
  spread_pct: number;
  estimated_profit_pct: number;
  volume_24h: number;
  status: 'active' | 'expired' | 'executing';
  detected_at: string;
}

interface PriceComparison {
  symbol: string;
  exchanges: Record<string, { price: number; volume_24h: number }>;
  max_spread_pct: number;
  best_buy: string;
  best_sell: string;
}

interface SpreadAlert {
  id: string;
  symbol: string;
  exchange_a: string;
  exchange_b: string;
  threshold_pct: number;
  status: 'active' | 'triggered' | 'disabled';
  last_triggered?: string;
}

const api = {
  get: (url: string) => fetch(url).then(r => r.json()),
  post: (url: string, data?: unknown) => fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: data ? JSON.stringify(data) : undefined,
  }).then(r => r.json()),
};

export default function ArbitragePage() {
  const { message } = App.useApp();
  const [opportunities, setOpportunities] = useState<ArbitrageOpportunity[]>([]);
  const [comparisons, setComparisons] = useState<PriceComparison[]>([]);
  const [alerts, setAlerts] = useState<SpreadAlert[]>([]);
  const [loading, setLoading] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [oppRes, cmpRes, alertRes] = await Promise.all([
        api.get('/api/arbitrage/opportunities'),
        api.get('/api/arbitrage/comparisons'),
        api.get('/api/arbitrage/alerts'),
      ]);
      if (oppRes.success) setOpportunities(Array.isArray(oppRes.data) ? oppRes.data : []);
      if (cmpRes.success) setComparisons(Array.isArray(cmpRes.data) ? cmpRes.data : []);
      if (alertRes.success) setAlerts(Array.isArray(alertRes.data) ? alertRes.data : []);
    } catch { /* ignore */ }
    setLoading(false);
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const handleScan = async () => {
    message.loading('正在扫描套利机会...');
    const res = await api.post('/api/arbitrage/scan');
    if (res.success) {
      message.success(`发现 ${res.data?.length || 0} 个套利机会`);
      loadData();
    } else {
      message.error(res.error || '扫描失败');
    }
  };

  const oppColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol' },
    {
      title: '买入', key: 'buy',
      render: (_: unknown, r: ArbitrageOpportunity) => (
        <Space direction="vertical" size={0}>
          <Tag color="green">{r.buy_exchange}</Tag>
          <span>${r.buy_price?.toFixed(2)}</span>
        </Space>
      ),
    },
    {
      title: '卖出', key: 'sell',
      render: (_: unknown, r: ArbitrageOpportunity) => (
        <Space direction="vertical" size={0}>
          <Tag color="red">{r.sell_exchange}</Tag>
          <span>${r.sell_price?.toFixed(2)}</span>
        </Space>
      ),
    },
    {
      title: '价差', dataIndex: 'spread_pct', key: 'spread_pct',
      render: (v: number) => (
        <span style={{ color: v > 0.5 ? '#52c41a' : v > 0.2 ? '#faad14' : '#8c8c8c', fontWeight: 600 }}>
          {v?.toFixed(3)}%
        </span>
      ),
    },
    {
      title: '预估利润', dataIndex: 'estimated_profit_pct', key: 'estimated_profit_pct',
      render: (v: number) => v ? <span style={{ color: '#52c41a', fontWeight: 600 }}>+{v.toFixed(3)}%</span> : '-',
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag color={v === 'active' ? 'green' : v === 'executing' ? 'blue' : 'default'}>
        {{ active: '活跃', expired: '已过期', executing: '执行中' }[v] || v}
      </Tag>,
    },
    { title: '发现时间', dataIndex: 'detected_at', key: 'detected_at', render: (v: string) => new Date(v).toLocaleString() },
  ];

  const cmpColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol' },
    {
      title: '交易所价格', dataIndex: 'exchanges', key: 'exchanges',
      render: (exchanges: PriceComparison['exchanges']) => (
        <Space wrap>
          {Object.entries(exchanges).map(([name, data]) => (
            <Tag key={name}>{name}: ${data.price?.toFixed(2)}</Tag>
          ))}
        </Space>
      ),
    },
    {
      title: '最大价差', dataIndex: 'max_spread_pct', key: 'max_spread_pct',
      render: (v: number) => <span style={{ fontWeight: 600, color: v > 0.3 ? '#52c41a' : '#8c8c8c' }}>{v?.toFixed(3)}%</span>,
    },
    {
      title: '最优路径', key: 'best',
      render: (_: unknown, r: PriceComparison) => (
        <Space>
          <Tag color="green">买: {r.best_buy}</Tag>
          <SwapOutlined />
          <Tag color="red">卖: {r.best_sell}</Tag>
        </Space>
      ),
    },
  ];

  const alertColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol' },
    { title: '交易所A', dataIndex: 'exchange_a', key: 'exchange_a' },
    { title: '交易所B', dataIndex: 'exchange_b', key: 'exchange_b' },
    {
      title: '价差阈值', dataIndex: 'threshold_pct', key: 'threshold_pct',
      render: (v: number) => <Progress percent={Math.min(v * 20, 100)} size="small" format={() => `${v}%`} />,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag color={v === 'active' ? 'green' : v === 'triggered' ? 'red' : 'default'}>
        {{ active: '监控中', triggered: '已触发', disabled: '已禁用' }[v] || v}
      </Tag>,
    },
    { title: '上次触发', dataIndex: 'last_triggered', key: 'last_triggered',
      render: (v: string) => v ? new Date(v).toLocaleString() : '未触发' },
  ];

  const activeOpps = opportunities.filter(o => o.status === 'active');

  return (
    <PageWrapper>
      <div style={{ padding: 24 }}>
        {activeOpps.length > 0 && (
          <Alert type="success" showIcon icon={<ThunderboltOutlined />}
            message={`发现 ${activeOpps.length} 个活跃套利机会`}
            description={`最大价差: ${Math.max(...activeOpps.map(o => o.spread_pct || 0)).toFixed(3)}%`}
            style={{ marginBottom: 16 }} />
        )}

        <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
          <Col span={6}>
            <Card size="small"><Statistic title="活跃机会" value={activeOpps.length} styles={{ content: { fontSize: 20 } }} /></Card>
          </Col>
          <Col span={6}>
            <Card size="small">
              <Statistic title="监控交易对" value={comparisons.length} styles={{ content: { fontSize: 20 } }} />
            </Card>
          </Col>
          <Col span={6}>
            <Card size="small">
              <Statistic title="价差告警" value={alerts.filter(a => a.status === 'active').length} styles={{ content: { fontSize: 20 } }} />
            </Card>
          </Col>
          <Col span={6}>
            <Card size="small">
              <Statistic title="最大价差" value={comparisons.length > 0 ? Math.max(...comparisons.map(c => c.max_spread_pct || 0)) : 0}
                suffix="%" precision={3} styles={{ content: { fontSize: 20 } }} />
            </Card>
          </Col>
        </Row>

        <Tabs defaultActiveKey="opportunities" items={[
          {
            key: 'opportunities',
            label: '套利机会',
            children: (
              <Card title="套利机会" extra={
                <Space>
                  <Button icon={<ReloadOutlined />} onClick={loadData}>刷新</Button>
                  <Button type="primary" icon={<ThunderboltOutlined />} onClick={handleScan}>扫描机会</Button>
                </Space>
              }>
                <Table dataSource={opportunities} columns={oppColumns} rowKey="id" loading={loading}
                  pagination={{ pageSize: 10 }} size="small" />
              </Card>
            ),
          },
          {
            key: 'comparison',
            label: '跨所比价',
            children: (
              <Card title="跨交易所价格对比" extra={<Button icon={<ReloadOutlined />} onClick={loadData}>刷新</Button>}>
                <Table dataSource={comparisons} columns={cmpColumns} rowKey="symbol" loading={loading}
                  pagination={{ pageSize: 10 }} size="small" />
              </Card>
            ),
          },
          {
            key: 'alerts',
            label: '价差告警',
            children: (
              <Card title="价差告警规则">
                <Table dataSource={alerts} columns={alertColumns} rowKey="id" loading={loading}
                  pagination={{ pageSize: 10 }} size="small" />
              </Card>
            ),
          },
        ]} />

        <Card size="small" style={{ marginTop: 16 }}>
          <Space>
            <WarningOutlined style={{ color: '#faad14' }} />
            <span style={{ color: '#8c8c8c' }}>
              套利交易存在风险：资金转移延迟、价格波动、手续费、滑点等可能导致实际收益低于预期。建议在模拟盘验证后再进行实盘操作。
            </span>
          </Space>
        </Card>
      </div>
    </PageWrapper>
  );
}
