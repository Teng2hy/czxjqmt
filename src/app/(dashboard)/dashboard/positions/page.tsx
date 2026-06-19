'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Table, Tag, Space, Typography, Button, Row, Col, Statistic } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import type { Position } from '@/types';
import { get } from '@/lib/api-client';

const { Title } = Typography;

export default function PositionsPage() {
  const [positions, setPositions] = useState<Position[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchPositions = useCallback(async () => {
    setLoading(true);
    const res = await get<Position[]>('/positions');
    if (res.success && res.data) {
      setPositions(res.data);
    }
    setLoading(false);
  }, []);

  useEffect(() => { fetchPositions(); }, [fetchPositions]);

  const totalPnl = positions.reduce((sum, p) => sum + Number(p.unrealized_pnl || 0), 0);
  const realPositions = positions.filter((p) => !p.is_paper);
  const paperPositions = positions.filter((p) => p.is_paper);

  const columns = [
    { title: '交易对', dataIndex: 'symbol', key: 'symbol', render: (v: string) => <Tag color="cyan">{v}</Tag> },
    {
      title: '方向', dataIndex: 'side', key: 'side',
      render: (v: string) => <Tag color={v === 'long' ? 'green' : 'red'}>{v === 'long' ? '多' : '空'}</Tag>,
    },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    {
      title: '开仓价', dataIndex: 'entry_price', key: 'entry_price',
      render: (v: string | number) => Number(v).toFixed(2),
    },
    {
      title: '标记价', dataIndex: 'mark_price', key: 'mark_price',
      render: (v: string | number | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '未实现盈亏', dataIndex: 'unrealized_pnl', key: 'unrealized_pnl',
      render: (v: string | number) => {
        const val = Number(v || 0);
        return <span style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f', fontWeight: 600 }}>{val.toFixed(2)}</span>;
      },
    },
    { title: '杠杆', dataIndex: 'leverage', key: 'leverage', render: (v: number) => `${v}x` },
    {
      title: '类型', dataIndex: 'is_paper', key: 'is_paper',
      render: (v: boolean) => v ? <Tag color="purple">模拟</Tag> : <Tag color="blue">实盘</Tag>,
    },
    {
      title: '开仓时间', dataIndex: 'opened_at', key: 'opened_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>持仓管理</Title>
        <Button icon={<ReloadOutlined />} onClick={fetchPositions}>刷新</Button>
      </div>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>总未实现盈亏</span>}
              value={totalPnl}
              precision={2}
              suffix="USDT"
              styles={{ content: { color: totalPnl >= 0 ? '#52c41a' : '#ff4d4f' } }}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>实盘持仓</span>}
              value={realPositions.length}
              styles={{ content: { color: '#e0e0e0' } }}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>模拟持仓</span>}
              value={paperPositions.length}
              styles={{ content: { color: '#e0e0e0' } }}
            />
          </Card>
        </Col>
      </Row>

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Table
          dataSource={positions}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 15 }}
          scroll={{ x: 1000 }}
        />
      </Card>
    </div>
  );
}
