'use client';

import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography, message, Row, Col, Statistic } from 'antd';
import { PlusOutlined, ReloadOutlined, ExperimentOutlined } from '@ant-design/icons';

const { Title } = Typography;

export default function PaperPage() {
  const [data, setData] = useState<{ positions: Record<string, unknown>[]; orders: Record<string, unknown>[]; balance: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/paper');
      const json = await res.json();
      if (json.success) setData(json.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmitOrder = async () => {
    const values = await form.validateFields();
    const res = await fetch('/api/paper', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...values, quantity: Number(values.quantity) }),
    });
    const json = await res.json();
    if (json.success) {
      message.success('模拟订单提交成功');
      setModalOpen(false);
      form.resetFields();
      fetchData();
    } else {
      message.error(json.error || '提交失败');
    }
  };

  const positionColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol', render: (v: string) => <Tag color="cyan">{v}</Tag> },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'long' ? 'green' : 'red'}>{v === 'long' ? '多' : '空'}</Tag>,
    },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    { title: '开仓价', dataIndex: 'entry_price', key: 'entry_price' },
    { title: '标记价', dataIndex: 'mark_price', key: 'mark_price' },
    {
      title: '未实现盈亏', dataIndex: 'unrealized_pnl', key: 'unrealized_pnl',
      render: (v: string) => {
        const val = Number(v || 0);
        return <span style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f' }}>{val.toFixed(2)}</span>;
      },
    },
  ];

  const orderColumns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol' },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'buy' ? 'green' : 'red'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    { title: '类型', dataIndex: 'order_type', key: 'order_type' },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    { title: '价格', dataIndex: 'avg_fill_price', key: 'avg_fill_price' },
    { title: '手续费', dataIndex: 'fee', key: 'fee' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag color="green">{v}</Tag>,
    },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>模拟盘交易</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
            模拟下单
          </Button>
        </Space>
      </div>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>模拟账户余额</span>}
              value={data?.balance || 0}
              precision={2}
              suffix="USDT"
              valueStyle={{ color: '#e0e0e0' }}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>当前持仓</span>}
              value={data?.positions?.length || 0}
              valueStyle={{ color: '#e0e0e0' }}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>累计订单</span>}
              value={data?.orders?.length || 0}
              valueStyle={{ color: '#e0e0e0' }}
            />
          </Card>
        </Col>
      </Row>

      <Card
        title={<span style={{ color: '#e0e0e0' }}>当前持仓</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Table
          dataSource={data?.positions || []}
          columns={positionColumns}
          rowKey="id"
          loading={loading}
          pagination={false}
        />
      </Card>

      <Card
        title={<span style={{ color: '#e0e0e0' }}>订单记录</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Table
          dataSource={data?.orders || []}
          columns={orderColumns}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10 }}
        />
      </Card>

      <Modal
        title="模拟下单"
        open={modalOpen}
        onOk={handleSubmitOrder}
        onCancel={() => setModalOpen(false)}
        okText="提交订单"
      >
        <Form form={form} layout="vertical">
          <Form.Item name="symbol" label="交易对" rules={[{ required: true }]}>
            <Select placeholder="选择交易对">
              <Select.Option value="BTC/USDT">BTC/USDT</Select.Option>
              <Select.Option value="ETH/USDT">ETH/USDT</Select.Option>
              <Select.Option value="SOL/USDT">SOL/USDT</Select.Option>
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
                <Select placeholder="选择类型">
                  <Select.Option value="market">市价</Select.Option>
                  <Select.Option value="limit">限价</Select.Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="quantity" label="数量" rules={[{ required: true }]}>
            <Input type="number" placeholder="输入数量" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
