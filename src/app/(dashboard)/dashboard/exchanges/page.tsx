'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Table, Button, Modal, Form, Input, Select, Tag, Space, Typography, App } from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import type { Exchange } from '@/types';
import { get, post } from '@/lib/api-client';

const { Title } = Typography;

export default function ExchangesPage() {
  const { message } = App.useApp();
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const fetchExchanges = useCallback(async () => {
    setLoading(true);
    const res = await get<Exchange[]>('/exchanges');
    if (res.success && res.data) {
      setExchanges(Array.isArray(res.data) ? res.data : []);
    }
    setLoading(false);
  }, []);

  useEffect(() => { fetchExchanges(); }, [fetchExchanges]);

  const handleAdd = async () => {
    const values = await form.validateFields();
    const res = await post<Exchange>('/exchanges', values);
    if (res.success) {
      message.success('交易所添加成功');
      setModalOpen(false);
      form.resetFields();
      fetchExchanges();
    } else {
      message.error(res.error || '添加失败');
    }
  };

  const columns = [
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '标识', dataIndex: 'slug', key: 'slug', render: (v: string) => <Tag>{v}</Tag> },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active',
      render: (v: boolean) => v ? <Tag color="green">启用</Tag> : <Tag color="red">禁用</Tag>,
    },
    {
      title: '创建时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => new Date(v).toLocaleString('zh-CN'),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>交易所管理</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchExchanges}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>添加交易所</Button>
        </Space>
      </div>

      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <Table
          dataSource={exchanges}
          columns={columns}
          rowKey="id"
          loading={loading}
          pagination={false}
          style={{ background: 'transparent' }}
        />
      </Card>

      <Modal
        title="添加交易所"
        open={modalOpen}
        onOk={handleAdd}
        onCancel={() => setModalOpen(false)}
        okText="确认添加"
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="交易所名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="例如: Gate.io" />
          </Form.Item>
          <Form.Item name="slug" label="标识" rules={[{ required: true, message: '请输入标识' }]}>
            <Select placeholder="选择交易所">
              <Select.Option value="gate">Gate.io</Select.Option>
              <Select.Option value="binance">Binance</Select.Option>
              <Select.Option value="okx">OKX</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
