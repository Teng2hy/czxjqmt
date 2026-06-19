'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  Card, Table, Button, Modal, Form, Input, Select, Tag, Space,
  Statistic, Row, Col, Tabs, Popconfirm, Progress, Badge, Tooltip, App,
} from 'antd';
import {
  CopyOutlined, PlusOutlined, DeleteOutlined, UserOutlined,
  RiseOutlined, FallOutlined, ReloadOutlined, StarFilled,
} from '@ant-design/icons';
import { PageWrapper } from '@/components/PageWrapper';
import { useUpDownColors } from '@/components/ThemeProvider';

interface SignalSource {
  id: string;
  name: string;
  description: string;
  owner_id: string;
  visibility: 'public' | 'private';
  symbols: string[];
  direction: 'long' | 'short' | 'both';
  status: 'active' | 'paused' | 'closed';
  total_signals: number;
  win_rate: number;
  total_return: number;
  max_drawdown: number;
  subscribers: number;
  created_at: string;
}

interface SignalFollower {
  id: string;
  source_id: string;
  source_name: string;
  follow_mode: 'fixed' | 'ratio' | 'multiplier';
  follow_value: number;
  max_amount: number;
  max_daily: number;
  sync_sl_tp: boolean;
  status: 'active' | 'paused';
  total_copied: number;
  pnl: number;
  created_at: string;
}

interface SignalLog {
  id: string;
  source_id: string;
  source_name: string;
  signal_type: 'buy' | 'sell' | 'close';
  symbol: string;
  price: number;
  quantity: number;
  stop_loss?: number;
  take_profit?: number;
  status: 'pending' | 'executed' | 'failed';
  followers_executed: number;
  followers_failed: number;
  created_at: string;
}

const api = {
  get: (url: string) => fetch(url).then(r => r.json()),
  post: (url: string, data?: unknown) => fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: data ? JSON.stringify(data) : undefined,
  }).then(r => r.json()),
  del: (url: string) => fetch(url, { method: 'DELETE' }).then(r => r.json()),
};

export default function CopyTradePage() {
  const { message } = App.useApp();
  const { upColor, downColor } = useUpDownColors();
  const [sources, setSources] = useState<SignalSource[]>([]);
  const [followers, setFollowers] = useState<SignalFollower[]>([]);
  const [logs, setLogs] = useState<SignalLog[]>([]);
  const [loading, setLoading] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [followOpen, setFollowOpen] = useState(false);
  const [selectedSource, setSelectedSource] = useState<SignalSource | null>(null);
  const [form] = Form.useForm();
  const [followForm] = Form.useForm();

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [srcRes, folRes, logRes] = await Promise.all([
        api.get('/api/copy-trade/signals'),
        api.get('/api/copy-trade/followers'),
        api.get('/api/copy-trade/logs?limit=50'),
      ]);
      if (srcRes.success) setSources(Array.isArray(srcRes.data) ? srcRes.data : []);
      if (folRes.success) setFollowers(Array.isArray(folRes.data) ? folRes.data : []);
      if (logRes.success) setLogs(Array.isArray(logRes.data) ? logRes.data : []);
    } catch { /* ignore */ }
    setLoading(false);
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const handleCreateSource = async () => {
    try {
      const values = await form.validateFields();
      const res = await api.post('/api/copy-trade/signals', values);
      if (res.success) {
        message.success('信号源创建成功');
        setCreateOpen(false);
        form.resetFields();
        loadData();
      } else {
        message.error(res.error || '创建失败');
      }
    } catch { /* validation */ }
  };

  const handleFollow = async () => {
    if (!selectedSource) return;
    try {
      const values = await followForm.validateFields();
      const res = await api.post(`/api/copy-trade/signals/${selectedSource.id}/follow`, values);
      if (res.success) {
        message.success('跟随成功');
        setFollowOpen(false);
        followForm.resetFields();
        loadData();
      } else {
        message.error(res.error || '跟随失败');
      }
    } catch { /* validation */ }
  };

  const handleUnfollow = async (id: string) => {
    const res = await api.del(`/api/copy-trade/followers/${id}`);
    if (res.success) { message.success('取消跟随'); loadData(); }
    else message.error(res.error || '操作失败');
  };

  const srcColumns = [
    {
      title: '信号源', dataIndex: 'name', key: 'name',
      render: (name: string, r: SignalSource) => (
        <Space direction="vertical" size={0}>
          <span style={{ fontWeight: 600 }}>{name}</span>
          <Space size={4}>
            <Tag color={r.visibility === 'public' ? 'blue' : 'default'}>{r.visibility === 'public' ? '公开' : '私有'}</Tag>
            <Tag color={r.status === 'active' ? 'green' : 'orange'}>{r.status === 'active' ? '活跃' : '暂停'}</Tag>
          </Space>
        </Space>
      ),
    },
    { title: '交易对', dataIndex: 'symbols', key: 'symbols', render: (s: string[]) => s?.join(', ') || '-' },
    {
      title: '胜率', dataIndex: 'win_rate', key: 'win_rate',
      render: (v: number) => <Progress percent={Math.round((v || 0) * 100)} size="small" />,
    },
    {
      title: '收益率', dataIndex: 'total_return', key: 'total_return',
      render: (v: number) => (
        <span style={{ color: v >= 0 ? upColor : downColor, fontWeight: 600 }}>
          {v >= 0 ? <RiseOutlined /> : <FallOutlined />} {(v * 100).toFixed(2)}%
        </span>
      ),
    },
    { title: '订阅者', dataIndex: 'subscribers', key: 'subscribers', render: (v: number) => <Space><UserOutlined />{v}</Space> },
    { title: '信号数', dataIndex: 'total_signals', key: 'total_signals' },
    {
      title: '操作', key: 'action',
      render: (_: unknown, r: SignalSource) => (
        <Button type="primary" size="small" icon={<CopyOutlined />}
          onClick={() => { setSelectedSource(r); followForm.setFieldsValue({ follow_mode: 'ratio', follow_value: 0.1 }); setFollowOpen(true); }}>
          跟随
        </Button>
      ),
    },
  ];

  const folColumns = [
    { title: '信号源', dataIndex: 'source_name', key: 'source_name' },
    {
      title: '跟随模式', dataIndex: 'follow_mode', key: 'follow_mode',
      render: (m: string) => ({ fixed: '固定手数', ratio: '资金比例', multiplier: '倍乘' }[m] || m),
    },
    { title: '跟随值', dataIndex: 'follow_value', key: 'follow_value' },
    { title: '最大金额', dataIndex: 'max_amount', key: 'max_amount', render: (v: number) => v ? `$${v}` : '无限制' },
    {
      title: '同步止损止盈', dataIndex: 'sync_sl_tp', key: 'sync_sl_tp',
      render: (v: boolean) => v ? <Tag color="green">是</Tag> : <Tag>否</Tag>,
    },
    { title: '已复制', dataIndex: 'total_copied', key: 'total_copied' },
    {
      title: '盈亏', dataIndex: 'pnl', key: 'pnl',
      render: (v: number) => <span style={{ color: v >= 0 ? upColor : downColor, fontWeight: 600 }}>${v.toFixed(2)}</span>,
    },
    {
      title: '操作', key: 'action',
      render: (_: unknown, r: SignalFollower) => (
        <Popconfirm title="确认取消跟随?" onConfirm={() => handleUnfollow(r.id)}>
          <Button danger size="small" icon={<DeleteOutlined />}>取消</Button>
        </Popconfirm>
      ),
    },
  ];

  const logColumns = [
    { title: '时间', dataIndex: 'created_at', key: 'created_at', render: (v: string) => new Date(v).toLocaleString() },
    { title: '信号源', dataIndex: 'source_name', key: 'source_name' },
    {
      title: '类型', dataIndex: 'signal_type', key: 'signal_type',
      render: (v: string) => <Tag color={v === 'buy' ? upColor : v === 'sell' ? downColor : 'default'}>
        {v === 'buy' ? '买入' : v === 'sell' ? '卖出' : '平仓'}
      </Tag>,
    },
    { title: '交易对', dataIndex: 'symbol', key: 'symbol' },
    { title: '价格', dataIndex: 'price', key: 'price', render: (v: number) => v?.toFixed(2) },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Badge status={v === 'executed' ? 'success' : v === 'failed' ? 'error' : 'processing'}
        text={{ pending: '待执行', executed: '已执行', failed: '失败' }[v] || v} />,
    },
    { title: '跟随成功/失败', key: 'followers', render: (_: unknown, r: SignalLog) =>
      <Space><span style={{ color: upColor }}>{r.followers_executed}</span>/<span style={{ color: downColor }}>{r.followers_failed}</span></Space> },
  ];

  const mySources = sources.filter(s => s.owner_id === 'me');
  const publicSources = sources.filter(s => s.visibility === 'public');

  return (
    <PageWrapper>
      <div style={{ padding: 24 }}>
        <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
          <Col span={6}>
            <Card size="small"><Statistic title="信号源" value={mySources.length} suffix="/ 公开" styles={{ content: { fontSize: 20 } }} /></Card>
          </Col>
          <Col span={6}>
            <Card size="small"><Statistic title="跟随中" value={followers.filter(f => f.status === 'active').length} styles={{ content: { fontSize: 20 } }} /></Card>
          </Col>
          <Col span={6}>
            <Card size="small"><Statistic title="总信号数" value={logs.length} styles={{ content: { fontSize: 20 } }} /></Card>
          </Col>
          <Col span={6}>
            <Card size="small">
              <Statistic title="跟随盈亏" value={followers.reduce((s, f) => s + (f.pnl || 0), 0)}
                precision={2} prefix="$"
                styles={{ content: { fontSize: 20, color: followers.reduce((s, f) => s + (f.pnl || 0), 0) >= 0 ? upColor : downColor } }} />
            </Card>
          </Col>
        </Row>

        <Tabs defaultActiveKey="signals" items={[
          {
            key: 'signals',
            label: '信号广场',
            children: (
              <Card title={<Space>信号广场 <Button size="small" icon={<ReloadOutlined />} onClick={loadData}>刷新</Button></Space>}
                extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>创建信号源</Button>}>
                <Table dataSource={publicSources} columns={srcColumns} rowKey="id" loading={loading}
                  pagination={{ pageSize: 10 }} size="small" />
              </Card>
            ),
          },
          {
            key: 'followers',
            label: `我的跟随 (${followers.length})`,
            children: (
              <Card title="我的跟随">
                <Table dataSource={followers} columns={folColumns} rowKey="id" loading={loading}
                  pagination={{ pageSize: 10 }} size="small" />
              </Card>
            ),
          },
          {
            key: 'logs',
            label: '信号日志',
            children: (
              <Card title="信号日志">
                <Table dataSource={logs} columns={logColumns} rowKey="id" loading={loading}
                  pagination={{ pageSize: 15 }} size="small" />
              </Card>
            ),
          },
          {
            key: 'my-signals',
            label: `我的信号源 (${mySources.length})`,
            children: (
              <Card title="我的信号源"
                extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>创建</Button>}>
                <Table dataSource={mySources} columns={srcColumns} rowKey="id" loading={loading}
                  pagination={{ pageSize: 10 }} size="small" />
              </Card>
            ),
          },
        ]} />

        {/* 创建信号源 */}
        <Modal title="创建信号源" open={createOpen} onOk={handleCreateSource} onCancel={() => setCreateOpen(false)} width={500}>
          <Form form={form} layout="vertical">
            <Form.Item name="name" label="信号源名称" rules={[{ required: true }]}>
              <Input placeholder="如：BTC趋势跟踪信号" />
            </Form.Item>
            <Form.Item name="description" label="描述">
              <Input.TextArea rows={2} placeholder="策略说明..." />
            </Form.Item>
            <Row gutter={12}>
              <Col span={12}>
                <Form.Item name="visibility" label="可见性" initialValue="public">
                  <Select options={[{ value: 'public', label: '公开' }, { value: 'private', label: '私有' }]} />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="direction" label="方向" initialValue="both">
                  <Select options={[{ value: 'long', label: '仅做多' }, { value: 'short', label: '仅做空' }, { value: 'both', label: '多空都做' }]} />
                </Form.Item>
              </Col>
            </Row>
            <Form.Item name="symbols" label="交易对">
              <Select mode="tags" placeholder="BTC/USDT, ETH/USDT..." />
            </Form.Item>
          </Form>
        </Modal>

        {/* 跟随配置 */}
        <Modal title={`跟随: ${selectedSource?.name || ''}`} open={followOpen} onOk={handleFollow}
          onCancel={() => setFollowOpen(false)} width={480}>
          <Form form={followForm} layout="vertical">
            <Form.Item name="follow_mode" label="跟随模式" rules={[{ required: true }]}>
              <Select options={[
                { value: 'fixed', label: '固定手数' },
                { value: 'ratio', label: '资金比例' },
                { value: 'multiplier', label: '倍乘' },
              ]} />
            </Form.Item>
            <Form.Item name="follow_value" label="跟随值" rules={[{ required: true }]}
              tooltip="固定手数/比例(0-1)/倍乘系数">
              <Input type="number" step="0.01" />
            </Form.Item>
            <Form.Item name="max_amount" label="单笔最大金额 (USD)">
              <Input type="number" placeholder="留空不限制" />
            </Form.Item>
            <Form.Item name="max_daily" label="每日最大跟随次数">
              <Input type="number" placeholder="留空不限制" />
            </Form.Item>
            <Form.Item name="sync_sl_tp" label="同步止损止盈" valuePropName="checked" initialValue={true}>
              <Select options={[{ value: true, label: '是' }, { value: false, label: '否' }]} />
            </Form.Item>
          </Form>
        </Modal>
      </div>
    </PageWrapper>
  );
}
