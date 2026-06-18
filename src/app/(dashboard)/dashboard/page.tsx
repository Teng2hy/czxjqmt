'use client';

import React, { useEffect, useState } from 'react';
import { Row, Col, Card, Statistic, Tag, Table, Typography, Spin, Alert } from 'antd';
import {
  ArrowUpOutlined,
  ArrowDownOutlined,
  ThunderboltOutlined,
  SafetyCertificateOutlined,
  OrderedListOutlined,
  PieChartOutlined,
  ExperimentOutlined,
} from '@ant-design/icons';
import type { DashboardStats } from '@/types';

const { Title } = Typography;

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/dashboard')
      .then((res) => res.json())
      .then((json) => {
        if (json.success) {
          setStats(json.data);
        } else {
          setError(json.error || '获取数据失败');
        }
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 400 }}>
        <Spin size="large" tip="加载中..." />
      </div>
    );
  }

  if (error) {
    return (
      <Alert
        type="error"
        message="加载失败"
        description={error}
        showIcon
        style={{ maxWidth: 600 }}
      />
    );
  }

  return (
    <div>
      <Title level={4} style={{ color: '#e0e0e0', marginBottom: 24 }}>
        控制台总览
      </Title>

      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>活跃策略</span>}
              value={stats?.activeStrategies || 0}
              prefix={<ThunderboltOutlined style={{ color: '#1677ff' }} />}
              valueStyle={{ color: '#e0e0e0' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>实盘持仓</span>}
              value={stats?.openPositions || 0}
              prefix={<PieChartOutlined style={{ color: '#722ed1' }} />}
              valueStyle={{ color: '#e0e0e0' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>实盘盈亏</span>}
              value={stats?.totalPnl || 0}
              precision={2}
              prefix={(stats?.totalPnl || 0) >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
              valueStyle={{ color: (stats?.totalPnl || 0) >= 0 ? '#52c41a' : '#ff4d4f' }}
              suffix="USDT"
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>风控警报</span>}
              value={stats?.riskAlerts || 0}
              prefix={<SafetyCertificateOutlined style={{ color: '#faad14' }} />}
              valueStyle={{ color: (stats?.riskAlerts || 0) > 0 ? '#ff4d4f' : '#52c41a' }}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} sm={12}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>今日订单</span>}
              value={stats?.todayOrders || 0}
              prefix={<OrderedListOutlined style={{ color: '#13c2c2' }} />}
              valueStyle={{ color: '#e0e0e0' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Statistic
              title={<span style={{ color: '#8c8c8c' }}>模拟盘盈亏</span>}
              value={stats?.paperPnl || 0}
              precision={2}
              prefix={<ExperimentOutlined style={{ color: '#eb2f96' }} />}
              valueStyle={{ color: (stats?.paperPnl || 0) >= 0 ? '#52c41a' : '#ff4d4f' }}
              suffix="USDT"
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col span={24}>
          <Card
            title={<span style={{ color: '#e0e0e0' }}>系统状态</span>}
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}
            styles={{ header: { borderColor: 'rgba(255,255,255,0.08)' } }}
          >
            <Row gutter={24}>
              <Col span={6}>
                <div style={{ color: '#8c8c8c', marginBottom: 4 }}>实盘交易</div>
                <Tag color="red">已关闭</Tag>
              </Col>
              <Col span={6}>
                <div style={{ color: '#8c8c8c', marginBottom: 4 }}>模拟交易</div>
                <Tag color="green">运行中</Tag>
              </Col>
              <Col span={6}>
                <div style={{ color: '#8c8c8c', marginBottom: 4 }}>风控引擎</div>
                <Tag color="green">正常</Tag>
              </Col>
              <Col span={6}>
                <div style={{ color: '#8c8c8c', marginBottom: 4 }}>数据同步</div>
                <Tag color="green">正常</Tag>
              </Col>
            </Row>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
