'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Table, Tag, Space, Typography, Select, Button } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import type { Order, PaginatedResponse } from '@/types';
import { get } from '@/lib/api-client';

const { Title } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  created: { color: 'default', text: '已创建' },
  submitted: { color: 'processing', text: '已提交' },
  partial: { color: 'orange', text: '部分成交' },
  filled: { color: 'green', text: '已成交' },
  cancelled: { color: 'default', text: '已取消' },
  failed: { color: 'red', text: '失败' },
};

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();

  const fetchOrders = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams({ page: String(page), page_size: '20' });
    if (statusFilter) params.set('status', statusFilter);
    const res = await get<PaginatedResponse<Order>>(`/orders?${params.toString()}`);
    if (res.success && res.data) {
      setOrders(res.data.data);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [page, statusFilter]);

  useEffect(() => { fetchOrders(); }, [fetchOrders]);

  const columns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol', render: (v: string) => <Tag color="cyan">{v}</Tag> },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'buy' ? 'green' : 'red'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    { title: '类型', dataIndex: 'order_type', key: 'order_type' },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    {
      title: '价格', dataIndex: 'price', key: 'price',
      render: (v: string | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '已成交', dataIndex: 'filled_quantity', key: 'filled_quantity',
      render: (v: string) => Number(v || 0).toFixed(4),
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Tag color={s.color}>{s.text}</Tag>;
      },
    },
    {
      title: '模拟', dataIndex: 'is_paper', key: 'is_paper',
      render: (v: boolean) => v ? <Tag color="purple">模拟</Tag> : <Tag color="blue">实盘</Tag>,
    },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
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
            <Select.Option value="created">已创建</Select.Option>
            <Select.Option value="submitted">已提交</Select.Option>
            <Select.Option value="partial">部分成交</Select.Option>
            <Select.Option value="filled">已成交</Select.Option>
            <Select.Option value="cancelled">已取消</Select.Option>
            <Select.Option value="failed">失败</Select.Option>
          </Select>
          <Button icon={<ReloadOutlined />} onClick={fetchOrders}>刷新</Button>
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
          scroll={{ x: 1000 }}
        />
      </Card>
    </div>
  );
}
