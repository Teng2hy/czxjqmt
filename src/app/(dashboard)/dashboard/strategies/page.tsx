'use client';

import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography, message, Badge, Dropdown } from 'antd';
import { PlusOutlined, ReloadOutlined, PlayCircleOutlined, PauseCircleOutlined, StopOutlined } from '@ant-design/icons';

const { Title } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  running: { color: 'green', text: '运行中' },
  paused: { color: 'orange', text: '已暂停' },
  stopped: { color: 'red', text: '已停止' },
  error: { color: 'red', text: '异常' },
};

const typeMap: Record<string, string> = {
  grid: '网格策略',
  macd: 'MACD策略',
  rsi: 'RSI策略',
  bollinger: '布林带策略',
  custom: '自定义策略',
};

export default function StrategiesPage() {
  const [strategies, setStrategies] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchStrategies = async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/strategies');
      const json = await res.json();
      if (json.success) setStrategies(json.data?.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchStrategies(); }, []);

  const handleCreate = async () => {
    const values = await form.validateFields();
    const res = await fetch('/api/strategies', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(values),
    });
    const json = await res.json();
    if (json.success) {
      message.success('策略创建成功');
      setModalOpen(false);
      form.resetFields();
      fetchStrategies();
    } else {
      message.error(json.error || '创建失败');
    }
  };

  const handleStatusChange = async (id: string, status: string) => {
    const res = await fetch(`/api/strategies/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
    const json = await res.json();
    if (json.success) {
      message.success(`策略已${status === 'running' ? '启动' : status === 'paused' ? '暂停' : '停止'}`);
      fetchStrategies();
    } else {
      message.error(json.error);
    }
  };

  const columns = [
    { title: '策略名称', dataIndex: 'name', key: 'name' },
    {
      title: '类型', dataIndex: 'type', key: 'type',
      render: (v: string) => <Tag color="blue">{typeMap[v] || v}</Tag>,
    },
    { title: '版本', dataIndex: 'version', key: 'version' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Badge color={s.color} text={<span style={{ color: '#e0e0e0' }}>{s.text}</span>} />;
      },
    },
    {
      title: '创建时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
    {
      title: '操作', key: 'action',
      render: (_: unknown, record: Record<string, unknown>) => (
        <Space>
          {record.status === 'draft' || record.status === 'stopped' ? (
            <Button size="small" type="link" icon={<PlayCircleOutlined />} onClick={() => handleStatusChange(record.id as string, 'running')}>启动</Button>
          ) : null}
          {record.status === 'running' ? (
            <Button size="small" type="link" icon={<PauseCircleOutlined />} onClick={() => handleStatusChange(record.id as string, 'paused')}>暂停</Button>
          ) : null}
          {record.status === 'running' || record.status === 'paused' ? (
            <Button size="small" type="link" danger icon={<StopOutlined />} onClick={() => handleStatusChange(record.id as string, 'stopped')}>停止</Button>
          ) : null}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>策略管理</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchStrategies}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>创建策略</Button>
        </Space>
      </div>

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Table
          dataSource={strategies}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10 }}
        />
      </Card>

      <Modal
        title="创建策略"
        open={modalOpen}
        onOk={handleCreate}
        onCancel={() => setModalOpen(false)}
        okText="确认创建"
        width={560}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="策略名称" rules={[{ required: true }]}>
            <Input placeholder="输入策略名称" />
          </Form.Item>
          <Form.Item name="type" label="策略类型" rules={[{ required: true }]}>
            <Select placeholder="选择策略类型">
              <Select.Option value="grid">网格策略</Select.Option>
              <Select.Option value="macd">MACD策略</Select.Option>
              <Select.Option value="rsi">RSI策略</Select.Option>
              <Select.Option value="bollinger">布林带策略</Select.Option>
              <Select.Option value="custom">自定义策略</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="description" label="策略描述">
            <Input.TextArea rows={3} placeholder="描述策略逻辑" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
