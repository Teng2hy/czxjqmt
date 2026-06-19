'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  Card, Table, Tag, Space, Typography, Select, Button,
  Modal, Form, InputNumber, Input, Switch, message, Popconfirm,
} from 'antd';
import {
  ReloadOutlined, PlusOutlined, SyncOutlined, StopOutlined,
} from '@ant-design/icons';
import type { Order, PaginatedResponse, Account } from '@/types';
import { get, post, del } from '@/lib/api-client';

const { Title } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  pending: { color: 'default', text: '待提交' },
  submitted: { color: 'processing', text: '已提交' },
  partial: { color: 'orange', text: '部分成交' },
  filled: { color: 'green', text: '已成交' },
  canceled: { color: 'default', text: '已取消' },
  rejected: { color: 'red', text: '风控拒绝' },
  error: { color: 'red', text: '错误' },
};

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [form] = Form.useForm();

  const fetchOrders = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams({ page: String(page), page_size: '20' });
    if (statusFilter) params.set('status', statusFilter);
    const res = await get<PaginatedResponse<Order>>(`/orders?${params.toString()}`);
    if (res.success && res.data) {
      setOrders(Array.isArray(res.data.data) ? res.data.data : []);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [page, statusFilter]);

  const fetchAccounts = useCallback(async () => {
    const res = await get<Account[]>('/accounts');
    if (res.success && res.data) {
      setAccounts(Array.isArray(res.data) ? res.data : []);    }
  }, []);

  useEffect(() => { fetchOrders(); }, [fetchOrders]);
  useEffect(() => { fetchAccounts(); }, [fetchAccounts]);

  const handleSubmitOrder = async () => {
    const values = await form.validateFields();
    setSubmitting(true);
    const res = await post<Order>('/orders', {
      ...values,
      is_paper: values.is_paper !== false,
      leverage: values.leverage || 1,
      market_type: values.market_type || 'spot',
    });
    if (res.success) {
      message.success(values.is_paper !== false ? '模拟订单已提交' : '订单已提交到交易所');
      setModalOpen(false);
      form.resetFields();
      fetchOrders();
    } else {
      message.error(res.error || '订单提交失败');
    }
    setSubmitting(false);
  };

  const handleCancel = async (orderId: string) => {
    const res = await del<Order>(`/orders/${orderId}/cancel`);
    if (res.success) {
      message.success('订单已取消');
      fetchOrders();
    } else {
      message.error(res.error || '取消失败');
    }
  };

  const handleSync = async (orderId: string) => {
    const res = await post<Order>(`/orders/${orderId}/sync`);
    if (res.success) {
      message.success('订单状态已同步');
      fetchOrders();
    } else {
      message.error(res.error || '同步失败');
    }
  };

  const columns = [
    {
      title: '交易对', dataIndex: 'symbol', key: 'symbol',
      render: (v: string) => <Tag color="cyan">{v}</Tag>,
    },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'buy' ? 'green' : 'red'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    {
      title: '类型', dataIndex: 'order_type', key: 'order_type',
      render: (v: string) => v === 'market' ? '市价' : '限价',
    },
    {
      title: '数量', dataIndex: 'quantity', key: 'quantity',
      render: (v: number) => Number(v).toFixed(6),
    },
    {
      title: '价格', dataIndex: 'price', key: 'price',
      render: (v: number | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '已成交', dataIndex: 'filled_quantity', key: 'filled_quantity',
      render: (v: number) => Number(v || 0).toFixed(4),
    },
    {
      title: '均 价', dataIndex: 'avg_fill_price', key: 'avg_fill_price',
      render: (v: number | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Tag color={s.color}>{s.text}</Tag>;
      },
    },
    {
      title: '模式', dataIndex: 'is_paper', key: 'is_paper',
      render: (v: boolean) => v ? <Tag color="purple">模拟</Tag> : <Tag color="blue">实盘</Tag>,
    },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
    {
      title: '操作', key: 'actions',
      render: (_: unknown, record: Order) => (
        <Space size="small">
          {['pending', 'submitted', 'partial'].includes(record.status) && (
            <>
              <Button
                size="small"
                icon={<SyncOutlined />}
                onClick={() => handleSync(record.id)}
              >
                同步
              </Button>
              <Popconfirm title="确认取消此订单？" onConfirm={() => handleCancel(record.id)}>
                <Button size="small" danger icon={<StopOutlined />}>
                  取消
                </Button>
              </Popconfirm>
            </>
          )}
          {record.error_message && (
            <span style={{ color: '#ff4d4f', fontSize: 12 }} title={record.error_message}>
              错误
            </span>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>订单管理</Title>
        <Space>
          <Select
            placeholder="筛选状态"
            allowClear
            style={{ width: 120 }}
            onChange={(v) => { setStatusFilter(v); setPage(1); }}
          >
            <Select.Option value="pending">待提交</Select.Option>
            <Select.Option value="submitted">已提交</Select.Option>
            <Select.Option value="partial">部分成交</Select.Option>
            <Select.Option value="filled">已成交</Select.Option>
            <Select.Option value="canceled">已取消</Select.Option>
            <Select.Option value="rejected">风控拒绝</Select.Option>
            <Select.Option value="error">错误</Select.Option>
          </Select>
          <Button icon={<ReloadOutlined />} onClick={fetchOrders}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
            提交订单
          </Button>
        </Space>
      </div>

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Table
          dataSource={orders}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={{
            current: page,
            total,
            pageSize: 20,
            onChange: setPage,
            showTotal: (t) => `共 ${t} 条`,
          }}
          scroll={{ x: 1200 }}
        />
      </Card>

      <Modal
        title="提交订单"
        open={modalOpen}
        onOk={handleSubmitOrder}
        onCancel={() => setModalOpen(false)}
        okText="提交"
        confirmLoading={submitting}
        width={560}
      >
        <Form form={form} layout="vertical" initialValues={{ order_type: 'market', is_paper: true, market_type: 'spot', leverage: 1 }}>
          <Form.Item name="account_id" label="交易账户" rules={[{ required: true, message: '请选择账户' }]}>
            <Select placeholder="选择交易账户">
              {accounts.map(a => (
                <Select.Option key={a.id} value={a.id}>
                  {a.name} ({a.exchange_slug || '未知'} - {a.mode === 'testnet' ? '测试网' : '实盘'})
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Space style={{ width: '100%' }} size={16}>
            <Form.Item name="symbol" label="交易对" rules={[{ required: true, message: '请输入交易对' }]} style={{ width: 200 }}>
              <Input placeholder="BTC/USDT" />
            </Form.Item>
            <Form.Item name="side" label="方向" rules={[{ required: true }]} style={{ width: 120 }}>
              <Select>
                <Select.Option value="buy">买入</Select.Option>
                <Select.Option value="sell">卖出</Select.Option>
              </Select>
            </Form.Item>
            <Form.Item name="order_type" label="类型" style={{ width: 120 }}>
              <Select>
                <Select.Option value="market">市价</Select.Option>
                <Select.Option value="limit">限价</Select.Option>
              </Select>
            </Form.Item>
          </Space>
          <Space style={{ width: '100%' }} size={16}>
            <Form.Item name="quantity" label="数量" rules={[{ required: true, message: '请输入数量' }]} style={{ width: 160 }}>
              <InputNumber min={0.000001} step={0.001} style={{ width: '100%' }} placeholder="0.001" />
            </Form.Item>
            <Form.Item name="price" label="价格 (限价单)" style={{ width: 160 }}>
              <InputNumber min={0} step={0.01} style={{ width: '100%' }} placeholder="市价单留空" />
            </Form.Item>
          </Space>
          <Space style={{ width: '100%' }} size={16}>
            <Form.Item name="market_type" label="市场类型" style={{ width: 120 }}>
              <Select>
                <Select.Option value="spot">现货</Select.Option>
                <Select.Option value="swap">合约</Select.Option>
              </Select>
            </Form.Item>
            <Form.Item name="leverage" label="杠杆倍数" style={{ width: 120 }}>
              <InputNumber min={1} max={125} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="is_paper" label="模拟盘" valuePropName="checked" style={{ width: 80 }}>
              <Switch />
            </Form.Item>
          </Space>
          <div style={{ padding: '8px 12px', background: 'rgba(255,255,255,0.04)', borderRadius: 6, marginTop: 8 }}>
            <span style={{ color: '#faad14', fontSize: 12 }}>
              注意：默认为模拟盘模式。关闭模拟盘开关将提交真实订单到交易所，请确认参数正确。
            </span>
          </div>
        </Form>
      </Modal>
    </div>
  );
}
