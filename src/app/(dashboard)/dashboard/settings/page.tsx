'use client';

import React from 'react';
import { Card, Typography, Descriptions, Tag, Switch, Form, Input, Button, message, Divider, Alert } from 'antd';

const { Title, Paragraph } = Typography;

export default function SettingsPage() {
  return (
    <div>
      <Title level={4} style={{ color: '#e0e0e0', marginBottom: 24 }}>系统设置</Title>

      <Card
        title={<span style={{ color: '#e0e0e0' }}>交易设置</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Alert
          type="warning"
          message="实盘交易默认关闭"
          description="为保护资金安全，实盘交易功能默认关闭。开启前请确保已充分测试策略和风控规则。"
          showIcon
          style={{ marginBottom: 16 }}
        />
        <Descriptions column={1} labelStyle={{ color: '#8c8c8c' }} contentStyle={{ color: '#e0e0e0' }}>
          <Descriptions.Item label="实盘交易">
            <Tag color="red">已关闭</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="默认模式">TestNet（测试网）</Descriptions.Item>
          <Descriptions.Item label="API Key 加密">AES-256-CBC</Descriptions.Item>
          <Descriptions.Item label="风控引擎">
            <Tag color="green">启用</Tag>
          </Descriptions.Item>
        </Descriptions>
      </Card>

      <Card
        title={<span style={{ color: '#e0e0e0' }}>API Key 加密密钥</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Paragraph style={{ color: '#8c8c8c' }}>
          API Key 使用 AES-256-CBC 加密存储。加密密钥通过环境变量 XUANJING_ENCRYPTION_KEY 配置。
          请确保在生产环境中设置强密钥，且不要将密钥提交到代码仓库。
        </Paragraph>
        <Form layout="vertical">
          <Form.Item label={<span style={{ color: '#8c8c8c' }}>当前加密密钥状态</span>}>
            <Tag color="orange">使用默认密钥（请在生产环境中更换）</Tag>
          </Form.Item>
        </Form>
      </Card>

      <Card
        title={<span style={{ color: '#e0e0e0' }}>风控默认规则</span>}
        style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
        styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
      >
        <Descriptions column={2} labelStyle={{ color: '#8c8c8c' }} contentStyle={{ color: '#e0e0e0' }}>
          <Descriptions.Item label="账户级-最大日亏损">10,000 USDT</Descriptions.Item>
          <Descriptions.Item label="账户级-最大日订单数">500</Descriptions.Item>
          <Descriptions.Item label="策略级-最大持仓数">10</Descriptions.Item>
          <Descriptions.Item label="订单级-最大单笔金额">5,000 USDT</Descriptions.Item>
          <Descriptions.Item label="交易对级-集中度限制">5</Descriptions.Item>
          <Descriptions.Item label="账户级-最大回撤">20%</Descriptions.Item>
        </Descriptions>
      </Card>
    </div>
  );
}
