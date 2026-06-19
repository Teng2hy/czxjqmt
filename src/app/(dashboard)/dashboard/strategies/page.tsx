'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography, Badge, Drawer, Descriptions, Tooltip, App } from 'antd';
import { PlusOutlined, ReloadOutlined, PlayCircleOutlined, PauseCircleOutlined, StopOutlined, HistoryOutlined, CheckCircleOutlined, RollbackOutlined } from '@ant-design/icons';
import type { Strategy, StrategyType, StrategyVersion } from '@/types';
import { get, post, patch } from '@/lib/api-client';

const { Title, Text } = Typography;

const statusMap: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  running: { color: 'green', text: '运行中' },
  paused: { color: 'orange', text: '已暂停' },
  stopped: { color: 'red', text: '已停止' },
  error: { color: 'red', text: '异常' },
  published: { color: 'blue', text: '已发布' },
  archived: { color: 'default', text: '已归档' },
};

const typeMap: Record<StrategyType, string> = {
  grid: '网格策略',
  macd: 'MACD策略',
  rsi: 'RSI策略',
  bollinger: '布林带策略',
  ma_cross: '均线交叉',
  trend_pullback_vwap_atr: '趋势回踩VWAP ATR',
  custom: '自定义策略',
};

export default function StrategiesPage() {
  const { message } = App.useApp();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  // 版本管理状态
  const [versionDrawerOpen, setVersionDrawerOpen] = useState(false);
  const [currentStrategy, setCurrentStrategy] = useState<Strategy | null>(null);
  const [versions, setVersions] = useState<StrategyVersion[]>([]);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [newVersionModalOpen, setNewVersionModalOpen] = useState(false);
  const [versionForm] = Form.useForm();

  const fetchStrategies = useCallback(async () => {
    setLoading(true);
    const res = await get<Strategy[]>('/strategies');
    if (res.success && res.data) {
      setStrategies(Array.isArray(res.data) ? res.data : []);
    }
    setLoading(false);
  }, []);

  useEffect(() => { fetchStrategies(); }, [fetchStrategies]);

  const handleCreate = async () => {
    const values = await form.validateFields();
    const res = await post<Strategy>('/strategies', values);
    if (res.success) {
      message.success('策略创建成功');
      setModalOpen(false);
      form.resetFields();
      fetchStrategies();
    } else {
      message.error(res.error || '创建失败');
    }
  };

  const handleStatusChange = async (id: string, status: string) => {
    const res = await patch<Strategy>(`/strategies/${id}`, { status });
    if (res.success) {
      message.success(`策略已${status === 'running' ? '启动' : status === 'paused' ? '暂停' : '停止'}`);
      fetchStrategies();
    } else {
      message.error(res.error || '操作失败');
    }
  };

  // 版本管理
  const openVersionDrawer = async (strategy: Strategy) => {
    setCurrentStrategy(strategy);
    setVersionDrawerOpen(true);
    setVersionsLoading(true);
    const res = await get<StrategyVersion[]>(`/strategies/${strategy.id}/versions`);
    if (res.success && res.data) {
      setVersions(Array.isArray(res.data) ? res.data : []);
    }
    setVersionsLoading(false);
  };

  const handleCreateVersion = async () => {
    if (!currentStrategy) return;
    const values = await versionForm.validateFields();
    const res = await post<StrategyVersion>(
      `/strategies/${currentStrategy.id}/versions`,
      { params_json: values.params_json ? JSON.parse(values.params_json) : undefined, change_note: values.change_note }
    );
    if (res.success) {
      message.success('新版本创建成功');
      setNewVersionModalOpen(false);
      versionForm.resetFields();
      openVersionDrawer(currentStrategy);
    } else {
      message.error(res.error || '创建版本失败');
    }
  };

  const handlePublishVersion = async (versionId: string) => {
    if (!currentStrategy) return;
    const res = await post(`/strategies/${currentStrategy.id}/versions/${versionId}/publish`, {});
    if (res.success) {
      message.success('版本已发布');
      openVersionDrawer(currentStrategy);
    } else {
      message.error(res.error || '发布失败');
    }
  };

  const handleRollbackVersion = async (versionId: string) => {
    if (!currentStrategy) return;
    const res = await post(`/strategies/${currentStrategy.id}/versions/${versionId}/rollback`, {});
    if (res.success) {
      message.success('已回滚到该版本');
      fetchStrategies();
      openVersionDrawer(currentStrategy);
    } else {
      message.error(res.error || '回滚失败');
    }
  };

  const columns = [
    { title: '策略名称', dataIndex: 'name', key: 'name' },
    {
      title: '类型', dataIndex: 'type', key: 'type',
      render: (v: StrategyType) => <Tag color="blue">{typeMap[v] || v}</Tag>,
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
      render: (_: unknown, record: Strategy) => (
        <Space>
          {record.status === 'draft' || record.status === 'stopped' ? (
            <Button size="small" type="link" icon={<PlayCircleOutlined />} onClick={() => handleStatusChange(record.id, 'running')}>启动</Button>
          ) : null}
          {record.status === 'running' ? (
            <Button size="small" type="link" icon={<PauseCircleOutlined />} onClick={() => handleStatusChange(record.id, 'paused')}>暂停</Button>
          ) : null}
          {record.status === 'running' || record.status === 'paused' ? (
            <Button size="small" type="link" danger icon={<StopOutlined />} onClick={() => handleStatusChange(record.id, 'stopped')}>停止</Button>
          ) : null}
          <Tooltip title="版本管理">
            <Button size="small" type="link" icon={<HistoryOutlined />} onClick={() => openVersionDrawer(record)}>版本</Button>
          </Tooltip>
        </Space>
      ),
    },
  ];

  const versionColumns = [
    { title: '版本', dataIndex: 'version', key: 'version', width: 70 },
    { title: '标签', dataIndex: 'version_tag', key: 'version_tag', width: 90, render: (v: string) => v || '-' },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 90,
      render: (v: string) => {
        const s = statusMap[v] || { color: 'default', text: v };
        return <Badge color={s.color} text={<span style={{ color: '#e0e0e0' }}>{s.text}</span>} />;
      },
    },
    { title: '变更说明', dataIndex: 'change_log', key: 'change_log', ellipsis: true, render: (v: string) => v || '-' },
    {
      title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 150,
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
    {
      title: '操作', key: 'action', width: 140,
      render: (_: unknown, record: StrategyVersion) => (
        <Space size={4}>
          {record.status === 'draft' ? (
            <Button size="small" type="link" icon={<CheckCircleOutlined />} onClick={() => handlePublishVersion(record.id)}>发布</Button>
          ) : null}
          {record.status === 'archived' || record.status === 'published' ? (
            <Button size="small" type="link" icon={<RollbackOutlined />} onClick={() => handleRollbackVersion(record.id)}>回滚</Button>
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

      {/* 创建策略弹窗 */}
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
              <Select.Option value="ma_cross">均线交叉</Select.Option>
              <Select.Option value="custom">自定义策略</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="description" label="策略描述">
            <Input.TextArea rows={3} placeholder="描述策略逻辑" />
          </Form.Item>
        </Form>
      </Modal>

      {/* 版本管理抽屉 */}
      <Drawer
        title={<span style={{ color: '#e0e0e0' }}>版本管理 - {currentStrategy?.name}</span>}
        open={versionDrawerOpen}
        onClose={() => setVersionDrawerOpen(false)}
        size="large"
        styles={{ body: { background: '#0d1b2a' }, header: { background: '#0d1b2a', borderBottom: '1px solid rgba(255,255,255,0.08)' } }}
      >
        {currentStrategy && (
          <>
            <Descriptions
              size="small"
              bordered
              column={2}
              style={{ marginBottom: 16 }}
              styles={{ label: { background: '#0f1923', color: '#8c8c8c' }, content: { background: '#0f1923', color: '#e0e0e0' } }}
            >
              <Descriptions.Item label="策略类型">{typeMap[currentStrategy.type as StrategyType] || currentStrategy.type}</Descriptions.Item>
              <Descriptions.Item label="当前版本">v{currentStrategy.version}</Descriptions.Item>
              <Descriptions.Item label="运行状态">
                <Badge color={statusMap[currentStrategy.status]?.color || 'default'} text={statusMap[currentStrategy.status]?.text || currentStrategy.status} />
              </Descriptions.Item>
              <Descriptions.Item label="参数">
                <Text style={{ color: '#8c8c8c', fontSize: 12 }}>{JSON.stringify(currentStrategy.params_json)}</Text>
              </Descriptions.Item>
            </Descriptions>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <Text style={{ color: '#e0e0e0', fontWeight: 600 }}>版本历史</Text>
              <Button size="small" type="primary" icon={<PlusOutlined />} onClick={() => setNewVersionModalOpen(true)}>新建版本</Button>
            </div>

            <Table
              dataSource={versions}
              columns={versionColumns}
              rowKey="id"
              loading={versionsLoading}
              pagination={false}
              size="small"
            />
          </>
        )}
      </Drawer>

      {/* 新建版本弹窗 */}
      <Modal
        title="新建版本"
        open={newVersionModalOpen}
        onOk={handleCreateVersion}
        onCancel={() => setNewVersionModalOpen(false)}
        okText="确认创建"
        width={560}
      >
        <Form form={versionForm} layout="vertical">
          <Form.Item name="params_json" label="策略参数 (JSON)">
            <Input.TextArea rows={6} placeholder='例如: {"gridCount": 15, "lowerPrice": 25000}' />
          </Form.Item>
          <Form.Item name="change_note" label="变更说明">
            <Input.TextArea rows={2} placeholder="描述本次变更内容" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
