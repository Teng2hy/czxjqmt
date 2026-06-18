'use client';

import React, { useEffect, useState } from 'react';
import { Card, Table, Tag, Button, Modal, Form, Input, Select, Space, Typography, message, Tabs } from 'antd';
import { PlusOutlined, ReloadOutlined, SafetyCertificateOutlined } from '@ant-design/icons';

const { Title } = Typography;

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

export default function RiskPage() {
  const [rules, setRules] = useState<Record<string, unknown>[]>([]);
  const [events, setEvents] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const [rulesRes, eventsRes] = await Promise.all([
        fetch('/api/risk/rules'),
        fetch('/api/risk/events'),
      ]);
      const rulesJson = await rulesRes.json();
      const eventsJson = await eventsRes.json();
      if (rulesJson.success) setRules(rulesJson.data || []);
      if (eventsJson.success) setEvents(eventsJson.data?.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleAddRule = async () => {
    const values = await form.validateFields();
    const res = await fetch('/api/risk/rules', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(values),
    });
    const json = await res.json();
    if (json.success) {
      message.success('风控规则创建成功');
      setModalOpen(false);
      form.resetFields();
      fetchData();
    } else {
      message.error(json.error || '创建失败');
    }
  };

  const ruleColumns = [
    {
      title: '层级', dataIndex: 'level', key: 'level',
      render: (v: string) => { const l = levelMap[v] || { color: 'default', text: v }; return <Tag color={l.color}>{l.text}</Tag>; },
    },
    { title: '规则类型', dataIndex: 'rule_type', key: 'rule_type' },
    { title: '阈值', dataIndex: 'threshold', key: 'threshold' },
    {
      title: '动作', dataIndex: 'action', key: 'action',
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
      title: '状态', dataIndex: 'is_active', key: 'is_active',
      render: (v: boolean) => v ? <Tag color="green">启用</Tag> : <Tag color="red">禁用</Tag>,
    },
  ];

  const eventColumns = [
    {
      title: '级别', dataIndex: 'level', key: 'level',
      render: (v: string) => { const l = levelMap[v] || { color: 'default', text: v }; return <Tag color={l.color}>{l.text}</Tag>; },
    },
    {
      title: '严重性', dataIndex: 'severity', key: 'severity',
      render: (v: string) => { const s = severityMap[v] || { color: 'default', text: v }; return <Tag color={s.color}>{s.text}</Tag>; },
    },
    { title: '消息', dataIndex: 'message', key: 'message', ellipsis: true },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
  ];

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
                />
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
            <Select placeholder="选择规则类型">
              <Select.Option value="max_position">最大持仓</Select.Option>
              <Select.Option value="max_loss">最大亏损</Select.Option>
              <Select.Option value="max_order_size">最大订单金额</Select.Option>
              <Select.Option value="daily_limit">日订单上限</Select.Option>
              <Select.Option value="max_drawdown">最大回撤</Select.Option>
              <Select.Option value="concentration_limit">集中度限制</Select.Option>
            </Select>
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
