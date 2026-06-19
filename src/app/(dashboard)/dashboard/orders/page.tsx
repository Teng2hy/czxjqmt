'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  Card, Table, Tag, Space, Typography, Select, Button,
  Modal, Form, InputNumber, Input, Switch, Popconfirm, App,
  DatePicker, Tooltip, Badge,
} from 'antd';
import {
  ReloadOutlined, PlusOutlined, SyncOutlined, StopOutlined,
  DeleteOutlined, ExportOutlined, ThunderboltOutlined,
} from '@ant-design/icons';
import type { Order, PaginatedResponse, Account } from '@/types';
import { get, post, del } from '@/lib/api-client';

const { Title } = Typography;
const { RangePicker } = DatePicker;

const statusMap: Record<string, { color: string; text: string }> = {
  pending: { color: 'default', text: '待提交' },
  submitted: { color: 'processing', text: '已提交' },
  partial: { color: 'orange', text: '部分成交' },
  filled: { color: 'green', text: '已成交' },
  canceled: { color: 'default', text: '已取消' },
  rejected: { color: 'red', text: '风控拒绝' },
  error: { color: 'red', text: '错误' },
  timeout: { color: 'volcano', text: '超时' },
  expired: { color: 'default', text: '已过期' },
};

export default function OrdersPage() {
  const { message } = App.useApp();
  const [orders, setOrders] = useState<Order[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [symbolFilter, setSymbolFilter] = useState<string | undefined>();
  const [sideFilter, setSideFilter] = useState<string | undefined>();
  const [selectedRowKeys, setSelectedRowKeys] = useState<string[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [form] = Form.useForm();

  const fetchOrders = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams({ page: String(page), page_size: '20' });
    if (statusFilter) params.set('status', statusFilter);
    if (symbolFilter) params.set('symbol', symbolFilter);
    if (sideFilter) params.set('side', sideFilter);
    const res = await get<PaginatedResponse<Order>>(`/orders?${params.toString()}`);
    if (res.success && res.data) {
      setOrders(Array.isArray(res.data.data) ? res.data.data : []);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [page, statusFilter, symbolFilter, sideFilter]);

  const fetchAccounts = useCallback(async () => {
    const res = await get<Account[]>('/accounts');
    if (res.success && res.data) {
      setAccounts(Array.isArray(res.data) ? res.data : []);
    }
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

  const handleSyncAll = async () => {
    const res = await post('/orders/sync-all');
    if (res.success) {
      message.success('全部订单同步完成');
      fetchOrders();
    } else {
      message.error(res.error || '同步失败');
    }
  };

  const handleBatchCancel = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请先选择要取消的订单');
      return;
    }
    const res = await post('/orders/batch-cancel', { order_ids: selectedRowKeys });
    if (res.success) {
      const data = res.data as { cancelled: number; failed: number } | null;
      message.success(`批量取消完成: 成功${data?.cancelled || 0}个, 失败${data?.failed || 0}个`);
      setSelectedRowKeys([]);
      fetchOrders();
    } else {
      message.error(res.error || '批量取消失败');
    }
  };

  const handleExport = () => {
    const csvRows = [
      ['ID', '交易对', '方向', '类型', '数量', '价格', '已成交', '均价', '状态', '模式', '时间'].join(','),
      ...orders.map(o => [
        o.id, o.symbol, o.side, o.order_type,
        o.quantity, o.price || '', o.filled_quantity,
        o.avg_fill_price || '', o.status,
        o.is_paper ? '模拟' : '实盘', o.created_at,
      ].join(','))
    ];
    const blob = new Blob([csvRows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `orders_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
    message.success('导出成功');
  };

  const columns = [
    {
      title: '交易对', dataIndex: 'symbol', key: 'symbol', width: 110,
      render: (v: string) => <Tag color="cyan">{v}</Tag>,
    },
    {
      title: '方向', dataIndex: 'side', key: 'side', width: 70,
      render: (v: string) => <Tag color={v === 'buy' ? 'green' : 'red'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    {
      title: '类型', dataIndex: 'order_type', key: 'order_type', width: 70,
      render: (v: string) => v === 'market' ? '市价' : '限价',
    },
    {
      title: '数量', dataIndex: 'quantity', key: 'quantity', width: 100,
      render: (v: number) => Number(v).toFixed(6),
    },
    {
      title: '价格', dataIndex: 'price', key: 'price', width: 100,
      render: (v: number | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '已成交', dataIndex: 'filled_quantity', key: 'filled_quantity', width: 100,
      render: (v: number) => Number(v || 0).toFixed(4),
    },
    {
      title: '均价', dataIndex: 'avg_fill_price', key: 'avg_fill_price', width: 100,
      render: (v: number | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '手续费', dataIndex: 'fee', key: 'fee', width: 80,
      render: (v: number | null) => v ? Number(v).toFixed(4) : '-',
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Tag color={s.color}>{s.text}</Tag>;
      },
    },
    {
      title: '模式', dataIndex: 'is_paper', key: 'is_paper', width: 70,
      render: (v: boolean) => v ? <Tag color="purple">模拟</Tag> : <Tag color="blue">实盘</Tag>,
    },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at', width: 150,
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
    {
      title: '操作', key: 'actions', width: 160, fixed: 'right' as const,
      render: (_: unknown, record: Order) => (
        <Space size="small">
          {['pending', 'submitted', 'partial'].includes(record.status) && (
            <>
              <Tooltip title="同步状态">
                <Button size="small" icon={<SyncOutlined />} onClick={() => handleSync(record.id)} />
              </Tooltip>
              <Popconfirm title="确认取消此订单？" onConfirm={() => handleCancel(record.id)}>
                <Tooltip title="取消订单">
                  <Button size="small" danger icon={<StopOutlined />} />
                </Tooltip>
              </Popconfirm>
            </>
          )}
          {record.error_message && (
            <Tooltip title={record.error_message}>
              <Badge status="error" />
            </Tooltip>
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
            value={statusFilter}
            onChange={(v) => { setStatusFilter(v); setPage(1); }}
          >
            {Object.entries(statusMap).map(([k, v]) => (
              <Select.Option key={k} value={k}>{v.text}</Select.Option>
            ))}
          </Select>
          <Input
            placeholder="交易对筛选"
            allowClear
            style={{ width: 130 }}
            value={symbolFilter}
            onChange={(e) => { setSymbolFilter(e.target.value || undefined); setPage(1); }}
          />
          <Select
            placeholder="方向"
            allowClear
            style={{ width: 90 }}
            value={sideFilter}
            onChange={(v) => { setSideFilter(v); setPage(1); }}
          >
            <Select.Option value="buy">买入</Select.Option>
            <Select.Option value="sell">卖出</Select.Option>
          </Select>
          <Button icon={<ReloadOutlined />} onClick={fetchOrders}>刷新</Button>
          <Button icon={<SyncOutlined />} onClick={handleSyncAll}>同步全部</Button>
          <Button icon={<ExportOutlined />} onClick={handleExport}>导出</Button>
          {selectedRowKeys.length > 0 && (
            <Popconfirm
              title={`确认批量取消 ${selectedRowKeys.length} 个订单？`}
              onConfirm={handleBatchCancel}
            >
              <Button danger icon={<DeleteOutlined />}>
                批量取消 ({selectedRowKeys.length})
              </Button>
            </Popconfirm>
          )}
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
          rowSelection={{
            selectedRowKeys,
            onChange: (keys) => setSelectedRowKeys(keys as string[]),
            getCheckboxProps: (record) => ({
              disabled: !['pending', 'submitted', 'partial'].includes(record.status),
            }),
          }}
          pagination={{
            current: page,
            total,
            pageSize: 20,
            onChange: setPage,
            showTotal: (t) => `共 ${t} 条`,
            showSizeChanger: false,
          }}
          scroll={{ x: 1300 }}
          size="small"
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
