'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Table, Tag, Button, Modal, Form, Input, Select, Space, Typography, Tabs, Descriptions, Alert, Switch, Popconfirm, Badge, Statistic, App } from 'antd';
import { PlusOutlined, ReloadOutlined, SafetyCertificateOutlined, ThunderboltOutlined, StopOutlined, CheckCircleOutlined, ExclamationCircleOutlined } from '@ant-design/icons';
import type { RiskRule, RiskEvent, CircuitBreakerStatus, LiveGuardChecklist } from '@/types';
import { get, post } from '@/lib/api-client';

const { Title, Text } = Typography;

const levelMap: Record<string, { color: string; text: string }> = {
  account: { color: 'blue', text: '账户级' },
  exchange: { color: 'cyan', text: '交易所级' },
  strategy: { color: 'purple', text: '策略级' },
  symbol: { color: 'orange', text: '交易对级' },
  order: { color: 'red', text: '订单级' },
};

const severityMap: Record<string, { color: string; text: string }> = {
  info: { color: 'blue', text: '信息' },
  warning: { color: 'orange', text: '警告' },
  critical: { color: 'red', text: '严重' },
};

const breakerLevelMap: Record<string, { color: string; text: string }> = {
  alert: { color: 'gold', text: '一级-告警' },
  pause_new: { color: 'orange', text: '二级-暂停新仓' },
  pause_all: { color: 'red', text: '三级-全暂停' },
  emergency_close: { color: 'magenta', text: '四级-紧急平仓' },
};

const RULE_TYPE_OPTIONS = [
  // Account level
  { value: 'max_daily_loss_pct', label: '单日最大亏损比例(%)' },
  { value: 'max_drawdown_pct', label: '账户最大回撤(%)' },
  { value: 'max_positions', label: '最大同时持仓数' },
  { value: 'max_strategies', label: '最大运行策略数' },
  { value: 'allow_futures', label: '允许合约交易' },
  { value: 'allow_short', label: '允许做空' },
  { value: 'allow_live', label: '允许实盘交易' },
  // Exchange level
  { value: 'exchange_max_capital_pct', label: '交易所最大资金占比(%)' },
  { value: 'exchange_max_daily_loss', label: '交易所最大日亏损' },
  { value: 'exchange_max_positions', label: '交易所最大持仓数' },
  { value: 'exchange_max_order_freq', label: '交易所最大订单频率(次/分)' },
  // Strategy level
  { value: 'strategy_max_capital_pct', label: '策略最大资金占比(%)' },
  { value: 'strategy_max_loss_pct', label: '策略最大亏损比例(%)' },
  { value: 'strategy_max_drawdown', label: '策略最大回撤(%)' },
  { value: 'strategy_daily_max_trades', label: '策略每日最大交易次数' },
  { value: 'consecutive_loss_pause', label: '连续亏损暂停次数' },
  { value: 'allow_loss_adding', label: '允许亏损加仓' },
  { value: 'allow_reverse_open', label: '允许反向开仓' },
  // Symbol level
  { value: 'symbol_max_position_pct', label: '交易对最大仓位比例(%)' },
  { value: 'symbol_max_order_amount', label: '交易对最大订单金额' },
  { value: 'symbol_max_slippage_pct', label: '交易对最大滑点(%)' },
  { value: 'symbol_blacklist', label: '交易对黑名单' },
  // Order level
  { value: 'balance_check', label: '余额检查' },
  { value: 'position_limit', label: '仓位超限检查' },
  { value: 'max_leverage', label: '最大杠杆' },
  { value: 'stop_loss_required', label: '止损存在性检查' },
  { value: 'slippage_check', label: '滑点检查' },
  { value: 'duplicate_order_check', label: '重复下单检查' },
  { value: 'stale_price_check', label: '行情过期检查' },
  { value: 'order_freq_limit', label: '下单频率限制' },
  { value: 'min_order_size', label: '最小下单量' },
];

export default function RiskPage() {
  const { message } = App.useApp();
  const [rules, setRules] = useState<RiskRule[]>([]);
  const [events, setEvents] = useState<RiskEvent[]>([]);
  const [breakerStatus, setBreakerStatus] = useState<CircuitBreakerStatus | null>(null);
  const [liveChecklist, setLiveChecklist] = useState<LiveGuardChecklist | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchData = useCallback(async () => {
    setLoading(true);
    const [rulesRes, eventsRes, breakerRes] = await Promise.all([
      get<RiskRule[]>('/risk/rules'),
      get<{ data: RiskEvent[] }>('/risk/events'),
      get<CircuitBreakerStatus>('/circuit-breaker/status'),
    ]);
    if (rulesRes.success && rulesRes.data) setRules(Array.isArray(rulesRes.data) ? rulesRes.data : []);
    if (eventsRes.success && eventsRes.data) setEvents(Array.isArray(eventsRes.data.data) ? eventsRes.data.data : []);
    if (breakerRes.success && breakerRes.data) setBreakerStatus(breakerRes.data);
    setLoading(false);
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  const handleAddRule = async () => {
    const values = await form.validateFields();
    const res = await post<RiskRule>('/risk/rules', values);
    if (res.success) {
      message.success('风控规则创建成功');
      setModalOpen(false);
      form.resetFields();
      fetchData();
    } else {
      message.error(res.error || '创建失败');
    }
  };

  const handleToggleRule = async (ruleId: string) => {
    const res = await post<RiskRule>(`/risk/rules/${ruleId}/toggle`, {});
    if (res.success) {
      message.success('规则状态已切换');
      fetchData();
    } else {
      message.error(res.error || '切换失败');
    }
  };

  const handleDeleteRule = async (ruleId: string) => {
    const res = await post<boolean>(`/risk/rules/${ruleId}`, {});
    if (res.success) {
      message.success('规则已删除');
      fetchData();
    } else {
      message.error(res.error || '删除失败');
    }
  };

  const handleTriggerBreaker = async (level: string) => {
    const res = await post<CircuitBreakerStatus>('/circuit-breaker/trigger', { level, reason: '手动触发' });
    if (res.success) {
      message.warning(`熔断已触发: ${level}`);
      fetchData();
    } else {
      message.error(res.error || '触发失败');
    }
  };

  const handleResolveBreaker = async () => {
    const res = await post<CircuitBreakerStatus>('/circuit-breaker/resolve', { confirmed_by: 'operator' });
    if (res.success) {
      message.success('熔断已恢复');
      fetchData();
    } else {
      message.error(res.error || '恢复失败');
    }
  };

  const handleCheckLive = async (accountId: string) => {
    const res = await get<LiveGuardChecklist>(`/live-guard/checklist/${accountId}`);
    if (res.success && res.data) {
      setLiveChecklist(res.data);
    }
  };

  const handleEmergencyStop = async () => {
    const res = await post<{ paused: boolean }>('/live-guard/emergency-stop', {
      cancel_open_orders: true,
      close_positions: false,
    });
    if (res.success) {
      message.error('紧急停止已执行！所有交易已暂停');
      fetchData();
    }
  };

  const ruleColumns = [
    {
      title: '层级', dataIndex: 'level', key: 'level', width: 100,
      render: (v: string) => { const l = levelMap[v] || { color: 'default', text: v }; return <Tag color={l.color}>{l.text}</Tag>; },
    },
    { title: '规则类型', dataIndex: 'rule_type', key: 'rule_type', width: 180 },
    { title: '阈值', dataIndex: 'threshold', key: 'threshold', width: 100 },
    {
      title: '动作', dataIndex: 'action', key: 'action', width: 80,
      render: (v: string) => {
        const map: Record<string, { color: string; text: string }> = {
          reject: { color: 'red', text: '拒绝' },
          warn: { color: 'orange', text: '警告' },
          circuit_break: { color: 'volcano', text: '熔断' },
        };
        const a = map[v] || { color: 'default', text: v };
        return <Tag color={a.color}>{a.text}</Tag>;
      },
    },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80,
      render: (v: boolean, record: RiskRule) => (
        <Switch
          checked={v}
          checkedChildren="启用"
          unCheckedChildren="禁用"
          onChange={() => handleToggleRule(record.id)}
          size="small"
        />
      ),
    },
    {
      title: '操作', key: 'actions', width: 80,
      render: (_: unknown, record: RiskRule) => (
        <Popconfirm title="确认删除此规则？" onConfirm={() => handleDeleteRule(record.id)}>
          <Button size="small" danger type="link">删除</Button>
        </Popconfirm>
      ),
    },
  ];

  const eventColumns = [
    {
      title: '级别', dataIndex: 'level', key: 'level', width: 100,
      render: (v: string) => { const l = levelMap[v] || { color: 'default', text: v }; return <Tag color={l.color}>{l.text}</Tag>; },
    },
    {
      title: '严重性', dataIndex: 'severity', key: 'severity', width: 80,
      render: (v: string) => { const s = severityMap[v] || { color: 'default', text: v }; return <Tag color={s.color}>{s.text}</Tag>; },
    },
    { title: '消息', dataIndex: 'message', key: 'message', ellipsis: true },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at', width: 180,
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
  ];

  const breakerLevel = breakerStatus?.current_level || 'alert';
  const breakerInfo = breakerLevelMap[breakerLevel] || { color: 'default', text: breakerLevel };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>
          <SafetyCertificateOutlined style={{ marginRight: 8 }} />风控中心
        </Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
            添加规则
          </Button>
        </Space>
      </div>

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Tabs
          items={[
            {
              key: 'rules',
              label: '风控规则',
              children: (
                <Table
                  dataSource={rules}
                  columns={ruleColumns}
                  rowKey="id"
                  loading={loading}
                  pagination={false}
                  size="small"
                />
              ),
            },
            {
              key: 'events',
              label: '风控事件',
              children: (
                <Table
                  dataSource={events}
                  columns={eventColumns}
                  rowKey="id"
                  loading={loading}
                  pagination={{ pageSize: 15 }}
                  size="small"
                />
              ),
            },
            {
              key: 'breaker',
              label: (
                <span>
                  <ThunderboltOutlined style={{ marginRight: 4 }} />
                  熔断器 <Badge color={breakerInfo.color} />
                </span>
              ),
              children: (
                <div>
                  {breakerStatus && (
                    <>
                      <Alert
                        type={breakerStatus.is_paused ? 'error' : breakerLevel === 'alert' ? 'info' : 'warning'}
                        title={breakerStatus.is_paused ? `交易已暂停: ${breakerStatus.pause_reason}` : `当前熔断级别: ${breakerInfo.text}`}
                        showIcon
                        style={{ marginBottom: 16 }}
                      />
                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 24 }}>
                        <Card size="small" style={{ background: '#112240', borderColor: 'rgba(255,255,255,0.08)' }}>
                          <Statistic title="当前级别" value={breakerInfo.text} styles={{ content: { color: breakerInfo.color, fontSize: 16 } }} />
                        </Card>
                        <Card size="small" style={{ background: '#112240', borderColor: 'rgba(255,255,255,0.08)' }}>
                          <Statistic title="允许新开仓" value={breakerStatus.can_open_new_position ? '是' : '否'} styles={{ content: { color: breakerStatus.can_open_new_position ? '#52c41a' : '#ff4d4f', fontSize: 16 } }} />
                        </Card>
                        <Card size="small" style={{ background: '#112240', borderColor: 'rgba(255,255,255,0.08)' }}>
                          <Statistic title="允许交易" value={breakerStatus.can_trade ? '是' : '否'} styles={{ content: { color: breakerStatus.can_trade ? '#52c41a' : '#ff4d4f', fontSize: 16 } }} />
                        </Card>
                        <Card size="small" style={{ background: '#112240', borderColor: 'rgba(255,255,255,0.08)' }}>
                          <Statistic title="待恢复" value={breakerStatus.pending_recovery ? '是' : '否'} styles={{ content: { color: breakerStatus.pending_recovery ? '#faad14' : '#52c41a', fontSize: 16 } }} />
                        </Card>
                      </div>
                      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
                        <Popconfirm title="确认触发二级熔断（暂停新开仓）？" onConfirm={() => handleTriggerBreaker('pause_new')}>
                          <Button danger icon={<ThunderboltOutlined />}>触发熔断</Button>
                        </Popconfirm>
                        <Popconfirm title="确认恢复熔断？交易将恢复正常。" onConfirm={handleResolveBreaker}>
                          <Button type="primary" icon={<CheckCircleOutlined />} disabled={!breakerStatus.pending_recovery && breakerLevel === 'alert'}>
                            恢复交易
                          </Button>
                        </Popconfirm>
                      </div>
                      {breakerStatus.triggers && Object.keys(breakerStatus.triggers).length > 0 && (
                        <Table
                          dataSource={Object.entries(breakerStatus.triggers).map(([k, v]) => ({ key: k, ...v }))}
                          columns={[
                            { title: '触发器', dataIndex: 'key', key: 'key' },
                            { title: '计数', dataIndex: 'count', key: 'count' },
                            { title: '最后触发', dataIndex: 'last_triggered_at', key: 'last_triggered_at', render: (v: string | null) => v ? new Date(v).toLocaleString('zh-CN') : '-' },
                          ]}
                          pagination={false}
                          size="small"
                        />
                      )}
                    </>
                  )}
                </div>
              ),
            },
            {
              key: 'live',
              label: (
                <span>
                  <StopOutlined style={{ marginRight: 4 }} />
                  实盘防护
                </span>
              ),
              children: (
                <div>
                  <Alert
                    type="warning"
                    title="实盘交易需要满足所有前置条件"
                    description="启用实盘交易前，系统会自动检查所有安全条件。请确保风控配置完整、策略已测试。"
                    showIcon
                    style={{ marginBottom: 16 }}
                  />
                  <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
                    <Button onClick={() => handleCheckLive('2513604e-fda1-4f8b-a871-580166b22445')}>
                      检查实盘条件
                    </Button>
                    <Popconfirm
                      title="紧急停止将暂停所有交易！确认执行？"
                      onConfirm={handleEmergencyStop}
                    >
                      <Button danger icon={<ExclamationCircleOutlined />}>
                        紧急停止
                      </Button>
                    </Popconfirm>
                    <Button onClick={async () => {
                      const res = await post('/live-guard/resume', {});
                      if (res.success) { message.success('交易已恢复'); fetchData(); }
                    }}>
                      恢复交易
                    </Button>
                  </div>
                  {liveChecklist && (
                    <Card title="实盘条件检查" size="small" style={{ background: '#112240', borderColor: 'rgba(255,255,255,0.08)' }}>
                      <Descriptions column={1} size="small">
                        {liveChecklist.checks.map((c, i) => (
                          <Descriptions.Item key={i} label={c.name}>
                            <Tag color={c.passed ? 'green' : 'red'}>{c.passed ? '通过' : '未通过'}</Tag>
                            <Text style={{ color: '#8c8c8c' }}>{c.message}</Text>
                          </Descriptions.Item>
                        ))}
                      </Descriptions>
                      <div style={{ marginTop: 12, padding: '8px 12px', background: liveChecklist.can_enable ? 'rgba(82,196,26,0.1)' : 'rgba(255,77,79,0.1)', borderRadius: 6 }}>
                        <Text style={{ color: liveChecklist.can_enable ? '#52c41a' : '#ff4d4f' }}>
                          {liveChecklist.can_enable
                            ? `全部条件已满足 (${liveChecklist.passed_count}/${liveChecklist.checks.length})`
                            : `${liveChecklist.failed_count}项条件未满足 (${liveChecklist.passed_count}/${liveChecklist.checks.length})`}
                        </Text>
                      </div>
                    </Card>
                  )}
                </div>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title="添加风控规则"
        open={modalOpen}
        onOk={handleAddRule}
        onCancel={() => setModalOpen(false)}
        okText="确认添加"
        styles={{ body: { background: '#0d1b2a' } }}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="level" label="风控层级" rules={[{ required: true }]}>
            <Select placeholder="选择层级">
              <Select.Option value="account">账户级</Select.Option>
              <Select.Option value="exchange">交易所级</Select.Option>
              <Select.Option value="strategy">策略级</Select.Option>
              <Select.Option value="symbol">交易对级</Select.Option>
              <Select.Option value="order">订单级</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="rule_type" label="规则类型" rules={[{ required: true }]}>
            <Select placeholder="选择规则类型" showSearch optionFilterProp="label">
              {RULE_TYPE_OPTIONS.map(opt => (
                <Select.Option key={opt.value} value={opt.value} label={opt.label}>{opt.label}</Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="target_id" label="目标ID（可选）">
            <Input placeholder="留空则为全局规则" />
          </Form.Item>
          <Form.Item name="threshold" label="阈值" rules={[{ required: true }]}>
            <Input type="number" placeholder="输入阈值" />
          </Form.Item>
          <Form.Item name="action" label="触发动作">
            <Select placeholder="选择动作" defaultValue="reject">
              <Select.Option value="reject">拒绝</Select.Option>
              <Select.Option value="warn">警告</Select.Option>
              <Select.Option value="circuit_break">熔断</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
