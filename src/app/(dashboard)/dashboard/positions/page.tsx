'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  Card, Table, Tag, Space, Typography, Button, Row, Col, Statistic,
  Select, Progress, Tooltip, App,
} from 'antd';
import { ReloadOutlined, SyncOutlined, InfoCircleOutlined } from '@ant-design/icons';
import type { Position, Account } from '@/types';
import { get, post } from '@/lib/api-client';

const { Title, Text } = Typography;

export default function PositionsPage() {
  const { message } = App.useApp();
  const [positions, setPositions] = useState<Position[]>([]);
  const [loading, setLoading] = useState(true);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [syncing, setSyncing] = useState(false);

  const fetchPositions = useCallback(async () => {
    setLoading(true);
    const res = await get<Position[]>('/positions');
    if (res.success && res.data) {
      setPositions(Array.isArray(res.data) ? res.data : []);
    }
    setLoading(false);
  }, []);

  const fetchAccounts = useCallback(async () => {
    const res = await get<Account[]>('/accounts');
    if (res.success && res.data) {
      setAccounts(Array.isArray(res.data) ? res.data : []);
    }
  }, []);

  useEffect(() => { fetchPositions(); }, [fetchPositions]);
  useEffect(() => { fetchAccounts(); }, [fetchAccounts]);

  const handleSyncPositions = async (accountId: string) => {
    setSyncing(true);
    const syncRes = await post(`/positions/sync?account_id=${accountId}`);
    if (syncRes.success) {
      message.success('持仓已同步');
      fetchPositions();
    } else {
      message.error(syncRes.error || '同步失败');
    }
    setSyncing(false);
  };

  const handleSyncBalance = async (accountId: string) => {
    setSyncing(true);
    const res = await post(`/positions/balance-sync?account_id=${accountId}`);
    if (res.success) {
      message.success('余额已同步');
      fetchAccounts();
    } else {
      message.error(res.error || '余额同步失败');
    }
    setSyncing(false);
  };

  const totalPnl = positions.reduce((sum, p) => sum + Number(p.unrealized_pnl || 0), 0);
  const totalValue = positions.reduce((sum, p) => {
    const qty = Number(p.quantity || 0);
    const price = Number(p.mark_price || p.entry_price || 0);
    return sum + qty * price;
  }, 0);
  const realPositions = positions.filter((p) => !p.is_paper);
  const paperPositions = positions.filter((p) => p.is_paper);

  const calcPnlPercent = (pos: Position) => {
    const entry = Number(pos.entry_price || 0);
    const mark = Number(pos.mark_price || entry);
    if (entry <= 0) return 0;
    const pct = ((mark - entry) / entry) * 100;
    return pos.side === 'short' ? -pct : pct;
  };

  const columns = [
    {
      title: '交易对', dataIndex: 'symbol', key: 'symbol', width: 120,
      render: (v: string) => <Tag color="cyan" style={{ fontWeight: 600 }}>{v}</Tag>,
    },
    {
      title: '方向', dataIndex: 'side', key: 'side', width: 70,
      render: (v: string) => (
        <Tag color={v === 'long' ? 'green' : 'red'}>
          {v === 'long' ? '多' : '空'}
        </Tag>
      ),
    },
    {
      title: '数量', dataIndex: 'quantity', key: 'quantity', width: 100,
      render: (v: number) => Number(v).toFixed(6),
    },
    {
      title: '开仓价', dataIndex: 'entry_price', key: 'entry_price', width: 110,
      render: (v: number) => Number(v).toFixed(2),
    },
    {
      title: '标记价', dataIndex: 'mark_price', key: 'mark_price', width: 110,
      render: (v: number | null) => v ? Number(v).toFixed(2) : '-',
    },
    {
      title: '未实现盈亏', dataIndex: 'unrealized_pnl', key: 'unrealized_pnl', width: 130,
      render: (v: number, record: Position) => {
        const val = Number(v || 0);
        const pct = calcPnlPercent(record);
        return (
          <div>
            <span style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f', fontWeight: 600 }}>
              {val >= 0 ? '+' : ''}{val.toFixed(2)}
            </span>
            <Text style={{ color: val >= 0 ? '#52c41a' : '#ff4d4f', fontSize: 12, marginLeft: 4 }}>
              ({pct >= 0 ? '+' : ''}{pct.toFixed(2)}%)
            </Text>
          </div>
        );
      },
      sorter: (a: Position, b: Position) => Number(a.unrealized_pnl || 0) - Number(b.unrealized_pnl || 0),
    },
    {
      title: '收益率', key: 'pnl_pct', width: 120,
      render: (_: unknown, record: Position) => {
        const pct = calcPnlPercent(record);
        const absPct = Math.min(Math.abs(pct), 100);
        return (
          <Tooltip title={`收益率: ${pct.toFixed(2)}%`}>
            <Progress
              percent={absPct}
              size="small"
              strokeColor={pct >= 0 ? '#52c41a' : '#ff4d4f'}
              format={() => `${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%`}
            />
          </Tooltip>
        );
      },
    },
    {
      title: '杠杆', dataIndex: 'leverage', key: 'leverage', width: 70,
      render: (v: number) => <Tag color="orange">{v}x</Tag>,
    },
    {
      title: '类型', dataIndex: 'is_paper', key: 'is_paper', width: 70,
      render: (v: boolean) => v ? <Tag color="purple">模拟</Tag> : <Tag color="blue">实盘</Tag>,
    },
    {
      title: '开仓时间', dataIndex: 'opened_at', key: 'opened_at', width: 160,
      render: (v: string) => v ? new Date(v).toLocaleString('zh-CN') : '-',
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>持仓管理</Title>
        <Space>
          {accounts.length > 0 && (
            <>
              <Select
                placeholder="选择账户同步持仓"
                style={{ width: 200 }}
                onChange={(accountId) => handleSyncPositions(accountId)}
                loading={syncing}
                options={accounts.map(a => ({
                  value: a.id,
                  label: `${a.name} (${a.exchange_slug || '未知'})`,
                }))}
              />
              <Select
                placeholder="同步余额"
                style={{ width: 200 }}
                onChange={(accountId) => handleSyncBalance(accountId)}
                loading={syncing}
                options={accounts.map(a => ({
                  value: a.id,
                  label: `${a.name} 余额`,
                }))}
              />
            </>
          )}
          <Button icon={<ReloadOutlined />} onClick={fetchPositions}>刷新</Button>
        </Space>
      </div>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>总未实现盈亏</span>}
              value={totalPnl}
              precision={2}
              prefix={totalPnl >= 0 ? '+' : ''}
              suffix="USDT"
              styles={{ content: { color: totalPnl >= 0 ? '#52c41a' : '#ff4d4f', fontWeight: 700 } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>持仓总值</span>}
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
              title={<span style={{ color: '#8c8c8c' }}>实盘持仓</span>}
              value={realPositions.length}
              suffix="个"
              styles={{ content: { color: '#e0e0e0' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>模拟持仓</span>}
              value={paperPositions.length}
              suffix="个"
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
          pagination={{ pageSize: 15, showSizeChanger: true, showTotal: (t) => `共 ${t} 条` }}
          scroll={{ x: 1100 }}
          size="small"
          rowClassName={(_, index) => index % 2 === 0 ? '' : 'ant-table-row-striped'}
        />
      </Card>
    </div>
  );
}
