'use client';

import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography, message, Row, Col, Statistic, Descriptions } from 'antd';
import { PlusOutlined, ReloadOutlined, LineChartOutlined } from '@ant-design/icons';

const { Title } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  pending: { color: 'default', text: '等待中' },
  running: { color: 'processing', text: '执行中' },
  completed: { color: 'green', text: '已完成' },
  failed: { color: 'red', text: '失败' },
};

export default function BacktestPage() {
  const [results, setResults] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchResults = async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/backtest');
      const json = await res.json();
      if (json.success) setResults(json.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchResults(); }, []);

  const handleRunBacktest = async () => {
    const values = await form.validateFields();
    const res = await fetch('/api/backtest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...values, initial_capital: Number(values.initial_capital) }),
    });
    const json = await res.json();
    if (json.success) {
      message.success('回测执行完成');
      setModalOpen(false);
      form.resetFields();
      fetchResults();
    } else {
      message.error(json.error || '回测失败');
    }
  };

  const columns = [
    {
      title: '交易对', dataIndex: 'symbol', key: 'symbol',
      render: (v: string) => <Tag color="cyan">{v}</Tag>,
    },
    { title: '周期', dataIndex: 'timeframe', key: 'timeframe' },
    {
      title: '收益率', dataIndex: 'total_return', key: 'total_return',
      render: (v: string | null) => {
        const val = Number(v || 0);
        return <span style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f' }}>
          {(val * 100).toFixed(2)}%
        </span>;
      },
    },
    {
      title: '最大回撤', dataIndex: 'max_drawdown', key: 'max_drawdown',
      render: (v: string | null) => <span style={{ color: '#ff4d4f' }}>{((Number(v || 0)) * 100).toFixed(2)}%</span>,
    },
    {
      title: '胜率', dataIndex: 'win_rate', key: 'win_rate',
      render: (v: string | null) => `${((Number(v || 0)) * 100).toFixed(1)}%`,
    },
    {
      title: '盈亏比', dataIndex: 'profit_factor', key: 'profit_factor',
      render: (v: string | null) => Number(v || 0).toFixed(2),
    },
    {
      title: 'Sharpe', dataIndex: 'sharpe_ratio', key: 'sharpe_ratio',
      render: (v: string | null) => Number(v || 0).toFixed(2),
    },
    {
      title: '交易次数', dataIndex: 'total_trades', key: 'total_trades',
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Tag color={s.color}>{s.text}</Tag>;
      },
    },
    {
      title: '创建时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>回测系统</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchResults}>刷新</Button>
          <Button type="primary" icon={<LineChartOutlined />} onClick={() => setModalOpen(true)}>
            执行回测
          </Button>
        </Space>
      </div>

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Table
          dataSource={results}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10 }}
          scroll={{ x: 1200 }}
        />
      </Card>

      <Modal
        title="执行回测"
        open={modalOpen}
        onOk={handleRunBacktest}
        onCancel={() => setModalOpen(false)}
        okText="开始回测"
        width={560}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="strategy_id" label="策略ID" rules={[{ required: true }]}>
            <Input placeholder="输入策略ID" />
          </Form.Item>
          <Form.Item name="symbol" label="交易对" rules={[{ required: true }]}>
            <Select placeholder="选择交易对">
              <Select.Option value="BTC/USDT">BTC/USDT</Select.Option>
              <Select.Option value="ETH/USDT">ETH/USDT</Select.Option>
              <Select.Option value="SOL/USDT">SOL/USDT</Select.Option>
            </Select>
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="timeframe" label="K线周期" rules={[{ required: true }]}>
                <Select placeholder="选择周期">
                  <Select.Option value="1m">1分钟</Select.Option>
                  <Select.Option value="5m">5分钟</Select.Option>
                  <Select.Option value="1h">1小时</Select.Option>
                  <Select.Option value="4h">4小时</Select.Option>
                  <Select.Option value="1d">1天</Select.Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="initial_capital" label="初始资金" rules={[{ required: true }]}>
                <Input type="number" placeholder="例如: 10000" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="start_date" label="开始日期" rules={[{ required: true }]}>
                <Input type="date" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_date" label="结束日期" rules={[{ required: true }]}>
                <Input type="date" />
              </Form.Item>
            </Col>
          </Row>
        </Form>
      </Modal>
    </div>
  );
}
