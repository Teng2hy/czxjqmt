'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography,
  message, Row, Col, Statistic, Descriptions, Drawer,
} from 'antd';
import {
  LineChartOutlined, ReloadOutlined, EyeOutlined,
  ArrowUpOutlined, ArrowDownOutlined,
} from '@ant-design/icons';
import type { BacktestResult } from '@/types';
import { get, post } from '@/lib/api-client';

const { Title, Text } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  pending: { color: 'default', text: '等待中' },
  running: { color: 'processing', text: '执行中' },
  completed: { color: 'green', text: '已完成' },
  failed: { color: 'red', text: '失败' },
};

export default function BacktestPage() {
  const [results, setResults] = useState<BacktestResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [selectedResult, setSelectedResult] = useState<BacktestResult | null>(null);
  const [running, setRunning] = useState(false);
  const [form] = Form.useForm();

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

  const showDetail = (record: BacktestResult) => {
    setSelectedResult(record);
    setDetailOpen(true);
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
      title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 170,
      render: (v: string) => v ? new Date(v).toLocaleString('zh-CN') : '-',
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
                valueStyle={{ color: '#52c41a' }}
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

      <Drawer
        title="回测详情"
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={600}
      >
        {selectedResult && (
          <div>
            <Row gutter={16} style={{ marginBottom: 24 }}>
              <Col span={8}>
                <Statistic
                  title="总收益率"
                  value={(Number(selectedResult.total_return || 0) * 100)}
                  precision={2}
                  suffix="%"
                  valueStyle={{ color: Number(selectedResult.total_return || 0) >= 0 ? '#52c41a' : '#ff4d4f' }}
                />
              </Col>
              <Col span={8}>
                <Statistic
                  title="最大回撤"
                  value={(Number(selectedResult.max_drawdown || 0) * 100)}
                  precision={2}
                  suffix="%"
                  valueStyle={{ color: '#ff4d4f' }}
                />
              </Col>
              <Col span={8}>
                <Statistic
                  title="胜率"
                  value={(Number(selectedResult.win_rate || 0) * 100)}
                  precision={1}
                  suffix="%"
                />
              </Col>
            </Row>
            <Descriptions column={2} bordered size="small" labelStyle={{ color: '#8c8c8c' }}>
              <Descriptions.Item label="交易对">{selectedResult.symbol}</Descriptions.Item>
              <Descriptions.Item label="周期">{selectedResult.timeframe}</Descriptions.Item>
              <Descriptions.Item label="总交易次数">{selectedResult.total_trades}</Descriptions.Item>
              <Descriptions.Item label="盈亏比">{Number(selectedResult.profit_factor || 0).toFixed(2)}</Descriptions.Item>
              <Descriptions.Item label="Sharpe比率">{Number(selectedResult.sharpe_ratio || 0).toFixed(2)}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={statusMap[selectedResult.status]?.color || 'default'}>
                  {statusMap[selectedResult.status]?.text || selectedResult.status}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="创建时间" span={2}>
                {selectedResult.created_at ? new Date(selectedResult.created_at).toLocaleString('zh-CN') : '-'}
              </Descriptions.Item>
            </Descriptions>
          </div>
        )}
      </Drawer>
    </div>
  );
}
