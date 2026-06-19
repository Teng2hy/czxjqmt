'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Row, Col, Statistic, Table, Tag, Spin, Select, DatePicker, Button, Tabs, Modal, App } from 'antd';
import {
  WalletOutlined,
  DollarOutlined,
  ArrowUpOutlined,
  ArrowDownOutlined,
  SyncOutlined,
  ThunderboltOutlined,
  ExclamationCircleOutlined,
} from '@ant-design/icons';
import { PageWrapper } from '@/components/PageWrapper';
import { useTheme, useUpDownColors } from '@/components/ThemeProvider';

const { RangePicker } = DatePicker;

interface AccountOverview {
  account_id: string;
  account_name: string;
  exchange_name: string;
  exchange_slug: string;
  mode: string;
  is_active: boolean;
  total_assets: number;
  available_balance: number;
  frozen_balance: number;
  position_value: number;
  unrealized_pnl: number;
  today_fees: number;
  open_positions: number;
}

interface FundFlowRecord {
  id: string;
  type: string;
  symbol: string;
  side: string;
  amount: number;
  fee: number;
  net_amount: number;
  is_paper: boolean;
  created_at: string | null;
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
  opened_at: string | null;
  updated_at: string | null;
}

interface LiveCheckItem {
  name: string;
  passed: boolean;
  message: string;
}

export default function FundsPage() {
  const { message } = App.useApp();
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';
  const { upColor, downColor } = useUpDownColors();

  const textColor = isDark ? '#e0e0e0' : '#333';
  const subTextColor = isDark ? '#8c8c8c' : '#666';
  const cardBg = isDark ? '#0d1b2a' : '#fff';

  const [loading, setLoading] = useState(true);
  const [accounts, setAccounts] = useState<AccountOverview[]>([]);
  const [selectedAccount, setSelectedAccount] = useState<string | null>(null);
  const [fundFlows, setFundFlows] = useState<FundFlowRecord[]>([]);
  const [positions, setPositions] = useState<PositionDetail[]>([]);
  const [flowTotal, setFlowTotal] = useState(0);
  const [flowPage, setFlowPage] = useState(1);
  const [liveChecklist, setLiveChecklist] = useState<LiveCheckItem[]>([]);
  const [liveModalOpen, setLiveModalOpen] = useState(false);
  const [emergencyModalOpen, setEmergencyModalOpen] = useState(false);

  // Fetch accounts list
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch('/api/accounts');
        const json = await res.json();
        if (json.success && json.data) {
          // For each account, fetch overview
          const overviews: AccountOverview[] = [];
          const accList = Array.isArray(json.data) ? json.data : [];
          for (const acc of accList.slice(0, 5)) {
            try {
              const ovRes = await fetch(`/api/fund/overview/${acc.id}`);
              const ovJson = await ovRes.json();
              if (ovJson.success) overviews.push(ovJson.data);
            } catch { /* skip */ }
          }
          setAccounts(overviews);
          if (overviews.length > 0 && !selectedAccount) {
            setSelectedAccount(overviews[0].account_id);
          }
        }
      } catch (e) {
        console.error('Failed to fetch accounts', e);
      } finally {
        setLoading(false);
      }
    })();
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  // Fetch fund flows
  const fetchFlows = useCallback(async () => {
    if (!selectedAccount) return;
    try {
      const params = new URLSearchParams({ page: String(flowPage), page_size: '20' });
      params.set('account_id', selectedAccount);
      const res = await fetch(`/api/fund/flow?${params}`);
      const json = await res.json();
      if (json.success && json.data) {
        setFundFlows(Array.isArray(json.data.data) ? json.data.data : []);
        setFlowTotal(json.data.total || 0);
      }
    } catch (e) {
      console.error('Failed to fetch fund flows', e);
    }
  }, [selectedAccount, flowPage]);

  // Fetch positions
  const fetchPositions = useCallback(async () => {
    if (!selectedAccount) return;
    try {
      const res = await fetch(`/api/fund/positions/${selectedAccount}`);
      const json = await res.json();
      if (json.success) setPositions(Array.isArray(json.data) ? json.data : []);
    } catch (e) {
      console.error('Failed to fetch positions', e);
    }
  }, [selectedAccount]);

  useEffect(() => { fetchFlows(); fetchPositions(); }, [fetchFlows, fetchPositions]);

  // Live trading checklist
  const fetchLiveChecklist = useCallback(async () => {
    if (!selectedAccount) return;
    try {
      const res = await fetch(`/api/live/checklist/${selectedAccount}`);
      const json = await res.json();
      if (json.success && json.data) setLiveChecklist(Array.isArray(json.data.checks) ? json.data.checks : []);
    } catch (e) {
      console.error('Failed to fetch live checklist', e);
    }
  }, [selectedAccount]);

  // Enable live trading
  const handleEnableLive = async () => {
    if (!selectedAccount) return;
    try {
      const res = await fetch('/api/live/enable', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ account_id: selectedAccount, user_confirmed: true }),
      });
      const json = await res.json();
      if (json.success) {
        message.success('实盘交易已开启');
        setLiveModalOpen(false);
      } else {
        message.error(json.error?.detail || '开启失败');
      }
    } catch (e) {
      message.error('请求失败');
    }
  };

  // Disable live trading
  const handleDisableLive = async () => {
    if (!selectedAccount) return;
    try {
      const res = await fetch('/api/live/disable', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ account_id: selectedAccount }),
      });
      const json = await res.json();
      if (json.success) {
        message.success('已切换回模拟盘模式');
      } else {
        message.error(json.error?.detail || '关闭失败');
      }
    } catch (e) {
      message.error('请求失败');
    }
  };

  // Emergency stop
  const handleEmergencyStop = async (cancelOrders: boolean, closePositions: boolean) => {
    if (!selectedAccount) return;
    try {
      const res = await fetch('/api/live/emergency-stop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          account_id: selectedAccount,
          cancel_orders: cancelOrders,
          close_positions: closePositions,
          user_confirmed: true,
        }),
      });
      const json = await res.json();
      if (json.success) {
        message.warning(`紧急停止已执行: 撤单${json.data?.orders_cancelled || 0}个, 平仓${json.data?.positions_closed || 0}个`);
        setEmergencyModalOpen(false);
        fetchPositions();
        fetchFlows();
      } else {
        message.error(json.error?.detail || '执行失败');
      }
    } catch (e) {
      message.error('请求失败');
    }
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

  const currentAccount = accounts.find(a => a.account_id === selectedAccount);
  const isLive = currentAccount?.mode === 'live';

  return (
    <PageWrapper>
      {/* Live mode warning banner */}
      {isLive && (
        <div style={{
          background: 'rgba(255,77,79,0.1)',
          border: '2px solid #ff4d4f',
          borderRadius: 8,
          padding: '12px 20px',
          marginBottom: 16,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}>
          <span style={{ color: '#ff4d4f', fontWeight: 700, fontSize: 16 }}>
            <ExclamationCircleOutlined style={{ marginRight: 8 }} />
            实盘交易模式已开启 — 所有订单将发送至真实交易所
          </span>
          <div style={{ display: 'flex', gap: 8 }}>
            <Button danger onClick={() => setEmergencyModalOpen(true)}>
              <ThunderboltOutlined /> 紧急停止
            </Button>
            <Button onClick={handleDisableLive}>切换模拟盘</Button>
          </div>
        </div>
      )}

      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ color: textColor, margin: 0 }}>资金管理</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <Select
            placeholder="选择账户"
            value={selectedAccount || undefined}
            style={{ width: 200 }}
            onChange={(v) => setSelectedAccount(v)}
            options={accounts.map(a => ({
              label: `${a.account_name} (${a.exchange_name}${a.mode === 'live' ? ' - 实盘' : ''})`,
              value: a.account_id,
            }))}
          />
          {!isLive && (
            <Button type="primary" onClick={() => { fetchLiveChecklist(); setLiveModalOpen(true); }}>
              开启实盘交易
            </Button>
          )}
        </div>
      </div>

      {/* Account overview */}
      {currentAccount && (
        <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
          <Col xs={12} sm={8} md={6}>
            <Card size="small" style={{ background: cardBg }}>
              <Statistic title="总资产" value={currentAccount.total_assets} prefix={<DollarOutlined />} precision={2}
                styles={{ content: { color: textColor } }} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={6}>
            <Card size="small" style={{ background: cardBg }}>
              <Statistic title="可用余额" value={currentAccount.available_balance} precision={2}
                styles={{ content: { color: upColor } }} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={6}>
            <Card size="small" style={{ background: cardBg }}>
              <Statistic title="冻结资金" value={currentAccount.frozen_balance} precision={2}
                styles={{ content: { color: subTextColor } }} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={6}>
            <Card size="small" style={{ background: cardBg }}>
              <Statistic title="持仓市值" value={currentAccount.position_value} precision={2}
                styles={{ content: { color: textColor } }} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={6}>
            <Card size="small" style={{ background: cardBg }}>
              <Statistic title="未实现盈亏" value={currentAccount.unrealized_pnl} precision={4} prefix={currentAccount.unrealized_pnl >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
                styles={{ content: { color: currentAccount.unrealized_pnl >= 0 ? upColor : downColor } }} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={6}>
            <Card size="small" style={{ background: cardBg }}>
              <Statistic title="今日手续费" value={currentAccount.today_fees} precision={4}
                styles={{ content: { color: downColor } }} />
            </Card>
          </Col>
        </Row>
      )}

      <Tabs
        defaultActiveKey="positions"
        items={[
          {
            key: 'positions',
            label: '持仓详情',
            children: (
              <Card style={{ background: cardBg }}>
                <Table
                  dataSource={positions}
                  rowKey="id"
                  size="small"
                  pagination={{ pageSize: 10 }}
                  locale={{ emptyText: '暂无持仓' }}
                  columns={[
                    { title: '交易对', dataIndex: 'symbol', key: 'sym' },
                    { title: '方向', dataIndex: 'side', key: 'side', render: (s: string) => <Tag color={s === 'long' || s === 'buy' ? upColor : downColor}>{s}</Tag> },
                    { title: '数量', dataIndex: 'quantity', key: 'qty', render: (v: number) => v.toFixed(4) },
                    { title: '开仓价', dataIndex: 'entry_price', key: 'entry', render: (v: number) => v.toFixed(2) },
                    { title: '标记价', dataIndex: 'mark_price', key: 'mark', render: (v: number) => v.toFixed(2) },
                    { title: '未实现盈亏', dataIndex: 'unrealized_pnl', key: 'pnl', render: (v: number) => <span style={{ color: v >= 0 ? upColor : downColor }}>{v.toFixed(4)}</span> },
                    { title: '盈亏%', dataIndex: 'pnl_pct', key: 'pct', render: (v: number) => <span style={{ color: v >= 0 ? upColor : downColor }}>{v.toFixed(2)}%</span> },
                    { title: '杠杆', dataIndex: 'leverage', key: 'lev', render: (v: number) => v > 1 ? `${v}x` : '-' },
                    { title: '模拟', dataIndex: 'is_paper', key: 'paper', render: (v: boolean) => v ? <Tag>模拟</Tag> : <Tag color="blue">实盘</Tag> },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: 'flows',
            label: '资金流水',
            children: (
              <Card style={{ background: cardBg }}>
                <Table
                  dataSource={fundFlows}
                  rowKey="id"
                  size="small"
                  pagination={{ current: flowPage, total: flowTotal, pageSize: 20, onChange: setFlowPage }}
                  locale={{ emptyText: '暂无流水记录' }}
                  columns={[
                    { title: '时间', dataIndex: 'created_at', key: 'time', render: (v: string | null) => v ? new Date(v).toLocaleString('zh-CN') : '-' },
                    { title: '类型', dataIndex: 'type', key: 'type', render: (v: string) => <Tag color={v === 'inflow' ? upColor : downColor}>{v === 'inflow' ? '流入' : '流出'}</Tag> },
                    { title: '交易对', dataIndex: 'symbol', key: 'sym' },
                    { title: '方向', dataIndex: 'side', key: 'side' },
                    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: number) => v.toFixed(4) },
                    { title: '手续费', dataIndex: 'fee', key: 'fee', render: (v: number) => v.toFixed(4) },
                    { title: '净额', dataIndex: 'net_amount', key: 'net', render: (v: number) => <span style={{ color: v >= 0 ? upColor : downColor }}>{v.toFixed(4)}</span> },
                    { title: '模拟', dataIndex: 'is_paper', key: 'paper', render: (v: boolean) => v ? <Tag>模拟</Tag> : <Tag color="blue">实盘</Tag> },
                  ]}
                />
              </Card>
            ),
          },
        ]}
      />

      {/* Live trading enable modal */}
      <Modal
        title="开启实盘交易"
        open={liveModalOpen}
        onCancel={() => setLiveModalOpen(false)}
        onOk={handleEnableLive}
        okText="确认开启实盘"
        okButtonProps={{ danger: true }}
        width={600}
      >
        <div style={{ marginBottom: 16 }}>
          <ExclamationCircleOutlined style={{ color: '#faad14', fontSize: 20, marginRight: 8 }} />
          <span style={{ fontWeight: 600 }}>实盘交易将使用真实资金，请确认以下所有检查项均已通过</span>
        </div>
        {liveChecklist.map((item, idx) => (
          <div key={idx} style={{ padding: '6px 0', display: 'flex', alignItems: 'center', gap: 8 }}>
            <Tag color={item.passed ? 'green' : 'red'}>{item.passed ? '✓' : '✗'}</Tag>
            <span style={{ color: item.passed ? textColor : downColor }}>{item.message}</span>
          </div>
        ))}
        {liveChecklist.length === 0 && <div style={{ color: subTextColor, padding: 16, textAlign: 'center' }}>加载中...</div>}
      </Modal>

      {/* Emergency stop modal */}
      <Modal
        title="紧急停止"
        open={emergencyModalOpen}
        onCancel={() => setEmergencyModalOpen(false)}
        footer={null}
        width={500}
      >
        <div style={{ marginBottom: 16 }}>
          <ExclamationCircleOutlined style={{ color: '#ff4d4f', fontSize: 20, marginRight: 8 }} />
          <span style={{ fontWeight: 600, color: '#ff4d4f' }}>紧急停止将暂停所有交易活动</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <Button danger block onClick={() => handleEmergencyStop(false, false)}>
            仅暂停交易（保留持仓和挂单）
          </Button>
          <Button danger block onClick={() => handleEmergencyStop(true, false)}>
            暂停交易 + 撤销所有挂单
          </Button>
          <Button type="primary" danger block onClick={() => {
            Modal.confirm({
              title: '确认平仓？',
              content: '此操作将平掉所有持仓，不可撤销！',
              okText: '确认平仓',
              cancelText: '取消',
              okButtonProps: { danger: true },
              onOk: () => handleEmergencyStop(true, true),
            });
          }}>
            紧急平仓（暂停+撤单+平仓）
          </Button>
          <Button block onClick={() => setEmergencyModalOpen(false)}>取消</Button>
        </div>
      </Modal>
    </PageWrapper>
  );
}
