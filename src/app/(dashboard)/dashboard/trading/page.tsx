'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  Card, Row, Col, Statistic, Table, Tag, Spin, Select, Button, Form, InputNumber,
  Modal, Space, Divider, Badge, Tooltip, Radio, App,
} from 'antd';
import {
  ShoppingCartOutlined,
  CloseCircleOutlined,
  SyncOutlined,
  ThunderboltOutlined,
  DollarOutlined,
  ExclamationCircleOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import { PageWrapper } from '@/components/PageWrapper';
import { useTheme, useUpDownColors } from '@/components/ThemeProvider';

interface OrderRecord {
  id: string;
  symbol: string;
  side: string;
  type: string;
  quantity: number;
  price: number | null;
  avg_fill_price: number | null;
  filled_quantity: number | null;
  status: string;
  fee: number | null;
  is_paper: boolean;
  created_at: string | null;
  updated_at: string | null;
}

interface PositionDetail {
  id: string;
  symbol: string;
  side: string;
  quantity: number;
  entry_price: number;
  mark_price: number;
  unrealized_pnl: number;
  pnl_pct: number;
  leverage: number;
  position_value: number;
  is_paper: boolean;
}

interface TickerData {
  symbol: string;
  last: number;
  change_pct: number;
  high: number;
  low: number;
  volume: number;
}

export default function TradingPage() {
  const { message } = App.useApp();
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';
  const { upColor, downColor } = useUpDownColors();

  const textColor = isDark ? '#e0e0e0' : '#333';
  const subTextColor = isDark ? '#8c8c8c' : '#666';
  const cardBg = isDark ? '#0d1b2a' : '#fff';

  const [loading, setLoading] = useState(true);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [positions, setPositions] = useState<PositionDetail[]>([]);
  const [tickers, setTickers] = useState<Record<string, TickerData>>({});
  const [accounts, setAccounts] = useState<{ id: string; name: string; mode: string; exchange_slug: string }[]>([]);
  const [selectedAccount, setSelectedAccount] = useState<string | null>(null);
  const [orderModalOpen, setOrderModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [form] = Form.useForm();

  // Fetch accounts
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch('/api/accounts');
        const json = await res.json();
        if (json.success && json.data) {
          setAccounts(json.data.map((a: { id: string; name: string; mode: string; exchange_id: string }) => ({
            id: a.id, name: a.name, mode: a.mode, exchange_slug: a.exchange_id,
          })));
          if (json.data.length > 0) setSelectedAccount(json.data[0].id);
        }
      } catch (e) {
        console.error('Failed to fetch accounts', e);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  // Fetch orders and positions
  const fetchData = useCallback(async () => {
    try {
      const [ordersRes, posRes, tickerRes] = await Promise.all([
        fetch('/api/orders?limit=50'),
        fetch('/api/positions'),
        fetch('/api/orders/ticker'),
      ]);
      const ordersJson = await ordersRes.json();
      const posJson = await posRes.json();
      const tickerJson = await tickerRes.json();

      if (ordersJson.success) setOrders(Array.isArray(ordersJson.data) ? ordersJson.data : []);
      if (posJson.success) setPositions(Array.isArray(posJson.data) ? posJson.data : []);
      if (tickerJson.success && tickerJson.data) setTickers(tickerJson.data);
    } catch (e) {
      console.error('Failed to fetch trading data', e);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  // Submit order
  const handleSubmitOrder = async () => {
    try {
      const values = await form.validateFields();
      setSubmitting(true);

      const payload = {
        account_id: selectedAccount,
        symbol: values.symbol,
        side: values.side,
        type: values.order_type || 'limit',
        quantity: values.quantity,
        price: values.order_type === 'market' ? null : values.price,
      };

      const res = await fetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const json = await res.json();

      if (json.success) {
        message.success('订单已提交');
        setOrderModalOpen(false);
        form.resetFields();
        fetchData();
      } else {
        message.error(json.error?.detail || json.error?.message || '下单失败');
      }
    } catch (e) {
      if (e instanceof Error) {
        message.error(e.message);
      }
    } finally {
      setSubmitting(false);
    }
  };

  // Cancel order
  const handleCancelOrder = async (orderId: string) => {
    try {
      const res = await fetch(`/api/orders/${orderId}/cancel`, { method: 'DELETE' });
      const json = await res.json();
      if (json.success) {
        message.success('订单已撤销');
        fetchData();
      } else {
        message.error('撤单失败');
      }
    } catch {
      message.error('请求失败');
    }
  };

  // Sync orders
  const handleSyncOrders = async () => {
    try {
      const res = await fetch('/api/orders/sync-all', { method: 'POST' });
      const json = await res.json();
      if (json.success) {
        message.success('订单同步完成');
        fetchData();
      }
    } catch {
      message.error('同步失败');
    }
  };

  const currentAccount = accounts.find(a => a.id === selectedAccount);
  const isLive = currentAccount?.mode === 'live';

  const statusColorMap: Record<string, string> = {
    pending: 'orange', submitted: 'blue', partial: 'cyan',
    filled: 'green', canceled: 'default', rejected: 'red',
  };

  if (loading) {
    return (
      <PageWrapper>
        <div style={{ display: 'flex', justifyContent: 'center', padding: 80 }}>
          <Spin size="large" />
        </div>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper>
      {/* Live mode banner */}
      {isLive && (
        <div style={{
          background: 'rgba(255,77,79,0.08)',
          border: '1px solid rgba(255,77,79,0.3)',
          borderRadius: 8,
          padding: '8px 16px',
          marginBottom: 12,
          color: '#ff4d4f',
          fontWeight: 600,
          fontSize: 13,
        }}>
          <ExclamationCircleOutlined style={{ marginRight: 6 }} />
          实盘模式 — 订单将发送至真实交易所
        </div>
      )}

      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <h2 style={{ color: textColor, margin: 0 }}>实盘交易</h2>
        <Space wrap>
          <Select
            placeholder="选择账户"
            value={selectedAccount || undefined}
            style={{ width: 180 }}
            onChange={(v) => setSelectedAccount(v)}
            options={accounts.map(a => ({
              label: `${a.name} ${a.mode === 'live' ? '(实盘)' : '(模拟)'}`,
              value: a.id,
            }))}
          />
          <Button icon={<SyncOutlined />} onClick={handleSyncOrders}>同步订单</Button>
          <Button type="primary" icon={<ShoppingCartOutlined />} onClick={() => setOrderModalOpen(true)}>
            快速下单
          </Button>
        </Space>
      </div>

      {/* Quick stats */}
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={12} sm={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="挂单中" value={orders.filter(o => ['pending', 'submitted', 'partial'].includes(o.status)).length}
              styles={{ content: { color: '#faad14' } }} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="今日成交" value={orders.filter(o => o.status === 'filled').length}
              styles={{ content: { color: upColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="持仓数" value={positions.filter(p => p.quantity > 0).length}
              styles={{ content: { color: textColor } }} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small" style={{ background: cardBg }}>
            <Statistic title="未实现盈亏" value={positions.reduce((s, p) => s + p.unrealized_pnl, 0)} precision={4} prefix={<DollarOutlined />}
              styles={{ content: { color: positions.reduce((s, p) => s + p.unrealized_pnl, 0) >= 0 ? upColor : downColor } }} />
          </Card>
        </Col>
      </Row>

      {/* Positions */}
      <Card title={<span style={{ color: textColor }}>当前持仓</span>} style={{ background: cardBg, marginBottom: 16 }} size="small">
        <Table
          dataSource={positions.filter(p => p.quantity > 0)}
          rowKey="id"
          size="small"
          pagination={false}
          locale={{ emptyText: '暂无持仓' }}
          columns={[
            { title: '交易对', dataIndex: 'symbol', key: 'sym' },
            { title: '方向', dataIndex: 'side', key: 'side', render: (s: string) => <Tag color={s === 'long' || s === 'buy' ? upColor : downColor}>{s}</Tag> },
            { title: '数量', dataIndex: 'quantity', key: 'qty', render: (v: number) => v.toFixed(4) },
            { title: '开仓价', dataIndex: 'entry_price', key: 'entry', render: (v: number) => v.toFixed(2) },
            { title: '现价', dataIndex: 'mark_price', key: 'mark', render: (v: number) => v.toFixed(2) },
            { title: '盈亏', dataIndex: 'unrealized_pnl', key: 'pnl', render: (v: number) => <span style={{ color: v >= 0 ? upColor : downColor, fontWeight: 600 }}>{v.toFixed(4)}</span> },
            { title: '盈亏%', dataIndex: 'pnl_pct', key: 'pct', render: (v: number) => <span style={{ color: v >= 0 ? upColor : downColor }}>{v.toFixed(2)}%</span> },
            { title: '杠杆', dataIndex: 'leverage', key: 'lev', render: (v: number) => v > 1 ? <Tag color="orange">{v}x</Tag> : '-' },
            {
              title: '操作', key: 'action',
              render: (_: unknown, record: PositionDetail) => (
                <Button size="small" danger onClick={() => {
                  Modal.confirm({
                    title: `确认平仓 ${record.symbol}?`,
                    content: `数量: ${record.quantity}`,
                    onOk: async () => {
                      try {
                        const res = await fetch('/api/orders', {
                          method: 'POST',
                          headers: { 'Content-Type': 'application/json' },
                          body: JSON.stringify({
                            account_id: selectedAccount,
                            symbol: record.symbol,
                            side: record.side === 'long' ? 'sell' : 'buy',
                            type: 'market',
                            quantity: record.quantity,
                          }),
                        });
                        const json = await res.json();
                        if (json.success) {
                          message.success('平仓订单已提交');
                          fetchData();
                        } else {
                          message.error('平仓失败');
                        }
                      } catch { message.error('请求失败'); }
                    },
                  });
                }}>
                  平仓
                </Button>
              ),
            },
          ]}
        />
      </Card>

      {/* Orders */}
      <Card title={<span style={{ color: textColor }}>今日委托/成交</span>} style={{ background: cardBg }} size="small">
        <Table
          dataSource={orders}
          rowKey="id"
          size="small"
          pagination={{ pageSize: 10 }}
          columns={[
            { title: '时间', dataIndex: 'created_at', key: 'time', render: (v: string | null) => v ? new Date(v).toLocaleString('zh-CN') : '-', width: 150 },
            { title: '交易对', dataIndex: 'symbol', key: 'sym' },
            { title: '方向', dataIndex: 'side', key: 'side', render: (s: string) => <Tag color={s === 'buy' ? upColor : downColor}>{s === 'buy' ? '买入' : '卖出'}</Tag> },
            { title: '类型', dataIndex: 'type', key: 'type', render: (t: string) => t === 'market' ? '市价' : '限价' },
            { title: '数量', dataIndex: 'quantity', key: 'qty', render: (v: number) => v.toFixed(4) },
            { title: '价格', dataIndex: 'price', key: 'price', render: (v: number | null) => v ? v.toFixed(2) : '-' },
            { title: '成交价', dataIndex: 'avg_fill_price', key: 'fill', render: (v: number | null) => v ? v.toFixed(2) : '-' },
            { title: '状态', dataIndex: 'status', key: 'status', render: (s: string) => <Tag color={statusColorMap[s] || 'default'}>{s}</Tag> },
            { title: '手续费', dataIndex: 'fee', key: 'fee', render: (v: number | null) => v ? v.toFixed(4) : '-' },
            {
              title: '操作', key: 'action',
              render: (_: unknown, record: OrderRecord) => (
                ['pending', 'submitted', 'partial'].includes(record.status) ? (
                  <Button size="small" danger icon={<CloseCircleOutlined />} onClick={() => handleCancelOrder(record.id)}>
                    撤单
                  </Button>
                ) : null
              ),
            },
          ]}
        />
      </Card>

      {/* Order modal */}
      <Modal
        title="快速下单"
        open={orderModalOpen}
        onCancel={() => setOrderModalOpen(false)}
        onOk={handleSubmitOrder}
        okText={isLive ? '确认下单(实盘)' : '确认下单'}
        okButtonProps={isLive ? { danger: true } : {}}
        confirmLoading={submitting}
        width={480}
      >
        {isLive && (
          <div style={{ background: 'rgba(255,77,79,0.08)', padding: '8px 12px', borderRadius: 6, marginBottom: 12, color: '#ff4d4f', fontSize: 13 }}>
            <ExclamationCircleOutlined style={{ marginRight: 6 }} />
            当前为实盘模式，订单将发送至真实交易所
          </div>
        )}
        <Form form={form} layout="vertical" initialValues={{ side: 'buy', order_type: 'limit' }}>
          <Form.Item name="symbol" label="交易对" rules={[{ required: true, message: '请输入交易对' }]}>
            <Select
              showSearch
              placeholder="选择或输入交易对"
              options={['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'XRP/USDT', 'DOGE/USDT'].map(s => ({ label: s, value: s }))}
            />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="side" label="方向" rules={[{ required: true }]}>
                <Radio.Group buttonStyle="solid">
                  <Radio.Button value="buy" style={{ color: upColor }}>买入</Radio.Button>
                  <Radio.Button value="sell" style={{ color: downColor }}>卖出</Radio.Button>
                </Radio.Group>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="order_type" label="类型">
                <Radio.Group buttonStyle="solid">
                  <Radio.Button value="limit">限价</Radio.Button>
                  <Radio.Button value="market">市价</Radio.Button>
                </Radio.Group>
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="quantity" label="数量" rules={[{ required: true, message: '请输入数量' }]}>
            <InputNumber style={{ width: '100%' }} min={0} step={0.001} precision={4} />
          </Form.Item>
          <Form.Item name="price" label="价格">
            <InputNumber style={{ width: '100%' }} min={0} step={0.01} precision={2} />
          </Form.Item>
        </Form>
      </Modal>
    </PageWrapper>
  );
}
