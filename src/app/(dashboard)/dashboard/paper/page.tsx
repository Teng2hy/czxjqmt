'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography, Row, Col, Statistic, Popconfirm, App } from 'antd';
import { PlusOutlined, ReloadOutlined, UndoOutlined } from '@ant-design/icons';
import ReactEChartsCore from 'echarts-for-react/lib/core';
import * as echarts from 'echarts/core';
import { PieChart } from 'echarts/charts';
import { TooltipComponent, LegendComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import type { Order, Position } from '@/types';
import { get, post } from '@/lib/api-client';

echarts.use([PieChart, TooltipComponent, LegendComponent, CanvasRenderer]);

const { Title, Text } = Typography;

interface PaperData {
  positions: Position[];
  orders: Order[];
  balance: number;
}

export default function PaperPage() {
  const { message } = App.useApp();
  const [data, setData] = useState<PaperData | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchData = useCallback(async () => {
    setLoading(true);
    const res = await get<PaperData>('/paper');
    if (res.success && res.data) {
      setData(res.data);
    }
    setLoading(false);
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  const handleSubmitOrder = async () => {
    const values = await form.validateFields();
    const res = await post<Order>('/paper', { ...values, quantity: Number(values.quantity), price: values.price ? Number(values.price) : undefined });
    if (res.success) {
      message.success('模拟订单提交成功');
      setModalOpen(false);
      form.resetFields();
      fetchData();
    } else {
      message.error(res.error || '提交失败');
    }
  };

  const handleReset = async () => {
    const res = await post('/paper/reset', {});
    if (res.success) {
      message.success('模拟盘已重置');
      fetchData();
    } else {
      message.error(res.error || '重置失败');
    }
  };

  const totalPnl = (data?.positions || []).reduce((s: number, p: Position) => s + Number(p.unrealized_pnl || 0), 0);
  const totalValue = (data?.balance || 0) + totalPnl;

  const assetDistributionOption = data && data.positions.length > 0 ? {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'item' as const },
    legend: { bottom: 0, textStyle: { color: '#8c8c8c' } },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      label: { color: '#e0e0e0' },
      data: [
        { name: '可用余额', value: data.balance, itemStyle: { color: '#1677ff' } },
        ...data.positions.map((p: Position) => ({
          name: p.symbol,
          value: Number(p.quantity || 0) * Number(p.mark_price || p.entry_price || 0),
        })),
      ],
    }],
  } : null;

  const positionColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol', render: (v: string) => <Tag color="cyan">{v}</Tag> },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'long' ? 'green' : 'red'}>{v === 'long' ? '多' : '空'}</Tag>,
    },
    { title: '数量', dataIndex: 'quantity', key: 'quantity', render: (v: number) => Number(v).toFixed(4) },
    { title: '开仓价', dataIndex: 'entry_price', key: 'entry_price', render: (v: number) => Number(v).toFixed(2) },
    { title: '标记价', dataIndex: 'mark_price', key: 'mark_price', render: (v: number) => Number(v).toFixed(2) },
    {
      title: '未实现盈亏', dataIndex: 'unrealized_pnl', key: 'unrealized_pnl',
      render: (v: string | number) => {
        const val = Number(v || 0);
        return <span style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f', fontWeight: 500 }}>{val >= 0 ? '+' : ''}{val.toFixed(2)}</span>;
      },
    },
    {
      title: '盈亏比', key: 'pnl_pct',
      render: (_: unknown, record: Record<string, unknown>) => {
        const entry = Number(record.entry_price || 0);
        const mark = Number(record.mark_price || entry);
        if (!entry) return '-';
        const pct = ((mark - entry) / entry * 100) * (record.side === 'long' ? 1 : -1);
        return <span style={{ color: pct >= 0 ? '#52c41a' : '#ff4d4f' }}>{pct >= 0 ? '+' : ''}{pct.toFixed(2)}%</span>;
      },
    },
  ];

  const orderColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol', render: (v: string) => <Tag color="cyan">{v}</Tag> },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'buy' ? 'green' : 'red'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    {
      title: '类型', dataIndex: 'order_type', key: 'order_type',
      render: (v: string) => <Tag>{v === 'market' ? '市价' : v === 'limit' ? '限价' : v === 'stop' ? '止损' : v === 'take_profit' ? '止盈' : v}</Tag>,
    },
    { title: '数量', dataIndex: 'quantity', key: 'quantity', render: (v: number) => Number(v).toFixed(4) },
    { title: '价格', dataIndex: 'avg_fill_price', key: 'avg_fill_price', render: (v: number | null) => v ? Number(v).toFixed(2) : '-' },
    {
      title: '手续费', dataIndex: 'fee', key: 'fee',
      render: (v: number | null) => v ? <span style={{ color: '#8c8c8c' }}>{Number(v).toFixed(4)}</span> : '-',
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag color={v === 'filled' ? 'green' : v === 'pending' ? 'processing' : 'default'}>{v === 'filled' ? '已成交' : v === 'pending' ? '待成交' : v}</Tag>,
    },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => v ? new Date(v).toLocaleString('zh-CN') : '-',
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>模拟盘交易</Title>
        <Space>
          <Popconfirm title="确定重置模拟盘？所有数据将被清除" onConfirm={handleReset}>
            <Button icon={<UndoOutlined />}>重置</Button>
          </Popconfirm>
          <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
            模拟下单
          </Button>
        </Space>
      </div>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>总资产</span>}
              value={totalValue}
              precision={2}
              suffix="USDT"
              styles={{ content: { color: '#e0e0e0' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>可用余额</span>}
              value={data?.balance || 0}
              precision={2}
              suffix="USDT"
              styles={{ content: { color: '#e0e0e0' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>未实现盈亏</span>}
              value={totalPnl}
              precision={2}
              suffix="USDT"
              styles={{ content: { color: totalPnl >= 0 ? '#52c41a' : '#ff4d4f' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>当前持仓</span>}
              value={data?.positions?.length || 0}
              suffix="个"
              styles={{ content: { color: '#e0e0e0' } }}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={12}>
          <Card
            title={<span style={{ color: '#e0e0e0' }}>资产分布</span>}
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
          >
            {assetDistributionOption ? (
              <ReactEChartsCore echarts={echarts} option={assetDistributionOption} style={{ height: 250 }} />
            ) : (
              <div style={{ textAlign: 'center', padding: 40 }}><Text type="secondary">暂无持仓</Text></div>
            )}
          </Card>
        </Col>
        <Col span={12}>
          <Card
            title={<span style={{ color: '#e0e0e0' }}>当前持仓</span>}
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
          >
            <Table
              dataSource={(data?.positions as unknown as Record<string, unknown>[]) || []}
              columns={positionColumns}
              rowKey="id"
              loading={loading}
              pagination={false}
              size="small"
              locale={{ emptyText: <Text type="secondary">暂无持仓</Text> }}
            />
          </Card>
        </Col>
      </Row>

      <Card
        title={<span style={{ color: '#e0e0e0' }}>交易记录</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Table
          dataSource={(data?.orders as unknown as Record<string, unknown>[]) || []}
          columns={orderColumns}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10 }}
          size="small"
        />
      </Card>

      <Modal
        title="模拟下单"
        open={modalOpen}
        onOk={handleSubmitOrder}
        onCancel={() => setModalOpen(false)}
        okText="提交订单"
      >
        <Form form={form} layout="vertical" initialValues={{ order_type: 'market' }}>
          <Form.Item name="symbol" label="交易对" rules={[{ required: true }]}>
            <Select placeholder="选择交易对">
              <Select.Option value="BTC/USDT">BTC/USDT</Select.Option>
              <Select.Option value="ETH/USDT">ETH/USDT</Select.Option>
              <Select.Option value="SOL/USDT">SOL/USDT</Select.Option>
              <Select.Option value="BNB/USDT">BNB/USDT</Select.Option>
            </Select>
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="side" label="方向" rules={[{ required: true }]}>
                <Select placeholder="选择方向">
                  <Select.Option value="buy">买入</Select.Option>
                  <Select.Option value="sell">卖出</Select.Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="order_type" label="订单类型" rules={[{ required: true }]}>
                <Select placeholder="选择类型" onChange={(v: string) => {
                  if (v === 'market') form.setFieldValue('price', undefined);
                }}>
                  <Select.Option value="market">市价</Select.Option>
                  <Select.Option value="limit">限价</Select.Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="quantity" label="数量" rules={[{ required: true, message: '请输入数量' }]}>
            <Input type="number" placeholder="输入数量" min={0} step={0.001} />
          </Form.Item>
          <Form.Item
            noStyle
            shouldUpdate={(prev, cur) => prev.order_type !== cur.order_type}
          >
            {({ getFieldValue }) => {
              const orderType = getFieldValue('order_type');
              if (orderType === 'limit') {
                return (
                  <Form.Item name="price" label="限价价格" rules={[{ required: true, message: '请输入限价价格' }]}>
                    <Input type="number" placeholder="输入价格" min={0} step={0.01} />
                  </Form.Item>
                );
              }
              return null;
            }}
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
