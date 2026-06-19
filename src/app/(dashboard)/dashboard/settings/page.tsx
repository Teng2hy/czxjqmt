'use client';

import React, { useEffect, useState } from 'react';
import {
  Card, Typography, Descriptions, Tag, Form, Input, Button,
  Divider, Alert, Table, Modal, Space, Popconfirm, Badge, Tooltip, Select, App,
} from 'antd';
import {
  KeyOutlined, SafetyCertificateOutlined, DeleteOutlined,
  EyeInvisibleOutlined, PlusOutlined, SyncOutlined, CopyOutlined,
} from '@ant-design/icons';
import { get, post, del } from '@/lib/api-client';

const { Title, Paragraph, Text } = Typography;

interface Exchange {
  id: string;
  name: string;
  slug: string;
}

interface Account {
  id: string;
  name: string;
  exchange_id: string;
  mode: string;
  api_key_mask?: string;
  created_at: string;
}

interface ApiKeyInfo {
  id: string;
  account_id: string;
  key_mask: string;
  created_at: string;
}

export default function SettingsPage() {
  const { message } = App.useApp();
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [loading, setLoading] = useState(false);
  const [addKeyModalOpen, setAddKeyModalOpen] = useState(false);
  const [addKeyForm] = Form.useForm();
  const [addKeyLoading, setAddKeyLoading] = useState(false);
  const [healthStatus, setHealthStatus] = useState<Record<string, boolean>>({});
  const [syncing, setSyncing] = useState<string | null>(null);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [exRes, accRes] = await Promise.all([
        get<Exchange[]>('/exchanges'),
        get<Account[]>('/accounts'),
      ]);
      setExchanges(Array.isArray(exRes.data) ? exRes.data : []);
      setAccounts(Array.isArray(accRes.data) ? accRes.data : []);
    } catch {
      message.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchHealth = async () => {
    try {
      const res = await get<{ status: string; checks: Record<string, { status: string }> }>('/monitoring/health');
      if (res.data?.checks) {
        const healthMap: Record<string, boolean> = {};
        for (const [key, val] of Object.entries(res.data.checks)) {
          healthMap[key] = val.status === 'healthy';
        }
        setHealthStatus(healthMap);
      }
    } catch {
      /* ignore */
    }
  };

  useEffect(() => {
    fetchData();
    fetchHealth();
  }, []);

  const getExchangeName = (exchangeId: string) => {
    return exchanges.find(e => e.id === exchangeId)?.name || exchangeId;
  };

  const handleAddKey = async () => {
    try {
      const values = await addKeyForm.validateFields();
      setAddKeyLoading(true);
      await post('/accounts', {
        name: values.name,
        exchange_id: values.exchange_id,
        mode: values.mode || 'testnet',
        api_key: values.api_key,
        api_secret: values.api_secret,
      });
      message.success('API Key 添加成功');
      setAddKeyModalOpen(false);
      addKeyForm.resetFields();
      fetchData();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '添加失败';
      if (msg !== 'Validation failed') message.error(msg);
    } finally {
      setAddKeyLoading(false);
    }
  };

  const handleDeleteAccount = async (accountId: string) => {
    try {
      await del(`/accounts/${accountId}`);
      message.success('账户已删除');
      fetchData();
    } catch {
      message.error('删除失败');
    }
  };

  const handleSyncBalance = async (accountId: string) => {
    setSyncing(accountId);
    try {
      await post('/positions/sync', { account_id: accountId });
      message.success('余额同步成功');
    } catch {
      message.error('余额同步失败');
    } finally {
      setSyncing(null);
    }
  };

  const accountColumns = [
    {
      title: '账户名称',
      dataIndex: 'name',
      key: 'name',
      render: (name: string) => <Text style={{ color: '#e0e0e0' }}>{name}</Text>,
    },
    {
      title: '交易所',
      dataIndex: 'exchange_id',
      key: 'exchange',
      render: (id: string) => <Tag>{getExchangeName(id)}</Tag>,
    },
    {
      title: '模式',
      dataIndex: 'mode',
      key: 'mode',
      render: (mode: string) => (
        <Badge
          status={mode === 'live' ? 'error' : 'processing'}
          text={<Text style={{ color: mode === 'live' ? '#ff4d4f' : '#1677ff' }}>
            {mode === 'live' ? '实盘' : 'TestNet'}
          </Text>}
        />
      ),
    },
    {
      title: 'API Key',
      dataIndex: 'api_key_mask',
      key: 'key',
      render: (mask: string) => (
        <Tooltip title="密钥已加密存储，仅显示掩码">
          <Text code style={{ color: '#8c8c8c', fontSize: 12 }}>
            <EyeInvisibleOutlined /> {mask || '••••••••'}
          </Text>
        </Tooltip>
      ),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: unknown, record: Account) => (
        <Space>
          <Tooltip title="同步余额">
            <Button
              size="small"
              icon={<SyncOutlined spin={syncing === record.id} />}
              onClick={() => handleSyncBalance(record.id)}
              style={{ background: 'transparent', borderColor: 'rgba(255,255,255,0.15)', color: '#1677ff' }}
            />
          </Tooltip>
          <Tooltip title="复制Key掩码">
            <Button
              size="small"
              icon={<CopyOutlined />}
              onClick={() => {
                if (record.api_key_mask) {
                  navigator.clipboard.writeText(record.api_key_mask);
                  message.success('已复制');
                }
              }}
              style={{ background: 'transparent', borderColor: 'rgba(255,255,255,0.15)', color: '#8c8c8c' }}
            />
          </Tooltip>
          <Popconfirm
            title="确认删除此账户？"
            description="删除后API Key将无法恢复"
            onConfirm={() => handleDeleteAccount(record.id)}
            okText="删除"
            cancelText="取消"
            okButtonProps={{ danger: true }}
          >
            <Button
              size="small"
              danger
              icon={<DeleteOutlined />}
              style={{ background: 'transparent', borderColor: '#ff4d4f' }}
            />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>系统设置</Title>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setAddKeyModalOpen(true)}
        >
          添加 API Key
        </Button>
      </div>

      {/* System Status */}
      <Card
        title={<span style={{ color: '#e0e0e0' }}><SafetyCertificateOutlined /> 系统状态</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Descriptions column={3} styles={{ label: { color: '#8c8c8c' }, content: { color: '#e0e0e0' } }}>
          <Descriptions.Item label="数据库">
            <Badge status={healthStatus.database ? 'success' : 'error'} text={healthStatus.database ? '正常' : '异常'} />
          </Descriptions.Item>
          <Descriptions.Item label="风控引擎">
            <Badge status={healthStatus.risk_engine ? 'success' : 'error'} text={healthStatus.risk_engine ? '正常' : '异常'} />
          </Descriptions.Item>
          <Descriptions.Item label="实盘交易">
            <Tag color="red">已关闭</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="默认模式">TestNet（测试网）</Descriptions.Item>
          <Descriptions.Item label="API Key 加密">AES-256-GCM</Descriptions.Item>
          <Descriptions.Item label="交易所适配">Gate.io (ccxt)</Descriptions.Item>
        </Descriptions>
      </Card>

      {/* Trading Settings */}
      <Card
        title={<span style={{ color: '#e0e0e0' }}>交易设置</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Alert
          type="warning"
          title="实盘交易默认关闭"
          description="为保护资金安全，实盘交易功能默认关闭。开启前请确保已充分测试策略和风控规则。"
          showIcon
          style={{ marginBottom: 16 }}
        />
        <Descriptions column={2} styles={{ label: { color: '#8c8c8c' }, content: { color: '#e0e0e0' } }}>
          <Descriptions.Item label="账户级-最大日亏损">10,000 USDT</Descriptions.Item>
          <Descriptions.Item label="账户级-最大日订单数">500</Descriptions.Item>
          <Descriptions.Item label="策略级-最大持仓数">10</Descriptions.Item>
          <Descriptions.Item label="订单级-最大单笔金额">5,000 USDT</Descriptions.Item>
          <Descriptions.Item label="交易对级-集中度限制">5</Descriptions.Item>
          <Descriptions.Item label="账户级-最大回撤">20%</Descriptions.Item>
        </Descriptions>
      </Card>

      {/* API Key Management */}
      <Card
        title={<span style={{ color: '#e0e0e0' }}><KeyOutlined /> API Key 管理</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Paragraph style={{ color: '#8c8c8c', marginBottom: 16 }}>
          所有 API Key 使用 AES-256-GCM 加密存储，仅显示掩码。加密密钥通过环境变量 XUANJING_ENCRYPTION_KEY 配置。
        </Paragraph>
        <Table
          dataSource={accounts}
          columns={accountColumns}
          rowKey="id"
          loading={loading}
          pagination={false}
          size="small"
          style={{ background: 'transparent' }}
          locale={{ emptyText: <Text style={{ color: '#8c8c8c' }}>暂无 API Key，点击上方按钮添加</Text> }}
        />
      </Card>

      {/* Encryption Info */}
      <Card
        title={<span style={{ color: '#e0e0e0' }}>加密配置</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Descriptions column={1} styles={{ label: { color: '#8c8c8c' }, content: { color: '#e0e0e0' } }}>
          <Descriptions.Item label="加密算法">AES-256-GCM</Descriptions.Item>
          <Descriptions.Item label="密钥来源">环境变量 XUANJING_ENCRYPTION_KEY</Descriptions.Item>
          <Descriptions.Item label="当前状态">
            <Tag color="orange">使用默认密钥（请在生产环境中更换）</Tag>
          </Descriptions.Item>
        </Descriptions>
      </Card>

      {/* Add API Key Modal */}
      <Modal
        title="添加 API Key"
        open={addKeyModalOpen}
        onOk={handleAddKey}
        onCancel={() => { setAddKeyModalOpen(false); addKeyForm.resetFields(); }}
        confirmLoading={addKeyLoading}
        okText="添加"
        cancelText="取消"
        styles={{
          body: { background: '#0d1b2a', color: '#e0e0e0' },
          header: { background: '#0d1b2a', color: '#e0e0e0' },
          footer: { background: '#0d1b2a' },
        }}
      >
        <Form form={addKeyForm} layout="vertical" style={{ marginTop: 16 }}>
          <Form.Item name="name" label={<span style={{ color: '#8c8c8c' }}>账户名称</span>}
            rules={[{ required: true, message: '请输入账户名称' }]}>
            <Input placeholder="如: Gate TestNet 主账户" />
          </Form.Item>
          <Form.Item name="exchange_id" label={<span style={{ color: '#8c8c8c' }}>交易所</span>}
            rules={[{ required: true, message: '请选择交易所' }]}>
            <Select placeholder="选择交易所">
              {exchanges.map(e => (
                <Select.Option key={e.id} value={e.id}>{e.name}</Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="mode" label={<span style={{ color: '#8c8c8c' }}>交易模式</span>}
            initialValue="testnet">
            <Select>
              <Select.Option value="testnet">TestNet（测试网）</Select.Option>
              <Select.Option value="live">实盘</Select.Option>
            </Select>
          </Form.Item>
          <Divider style={{ borderColor: 'rgba(255,255,255,0.08)' }} />
          <Form.Item name="api_key" label={<span style={{ color: '#8c8c8c' }}>API Key</span>}
            rules={[{ required: true, message: '请输入 API Key' }]}>
            <Input.Password placeholder="输入 API Key" visibilityToggle />
          </Form.Item>
          <Form.Item name="api_secret" label={<span style={{ color: '#8c8c8c' }}>API Secret</span>}
            rules={[{ required: true, message: '请输入 API Secret' }]}>
            <Input.Password placeholder="输入 API Secret" visibilityToggle />
          </Form.Item>
          <Alert
            type="info"
            title="密钥将使用 AES-256-GCM 加密后存储，数据库中不会保存明文。"
            showIcon
            style={{ marginTop: 8 }}
          />
        </Form>
      </Modal>
    </div>
  );
}
