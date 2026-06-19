'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { Row, Col, Card, Statistic, Tag, Typography, Spin, Alert, Button } from 'antd';
import {
  ArrowUpOutlined,
  ArrowDownOutlined,
  ThunderboltOutlined,
  SafetyCertificateOutlined,
  OrderedListOutlined,
  ReloadOutlined,
  PieChartOutlined,
  ExperimentOutlined,
} from '@ant-design/icons';
import type { DashboardStats } from '@/types';
import { get } from '@/lib/api-client';

const { Title } = Typography;

const valueColor = (val: number, positive = '#52c41a', negative = '#ff4d4f') =>
  val >= 0 ? positive : negative;

export default function DashboardPage() {
  const [health, setHealth] = useState<Record<string, boolean> | null>(null);
  const [healthLoading, setHealthLoading] = useState(false);

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const res = await get<{ status: string; checks: Record<string, { status: string }> }>('/monitoring/health');
      if (res.success && res.data?.checks) {
        // Convert check statuses to booleans
        const healthMap: Record<string, boolean> = {};
        for (const [key, val] of Object.entries(res.data.checks)) {
          healthMap[key] = val.status === 'healthy';
        }
        setHealth(healthMap);
      }
    } catch { /* health check optional */ }
    setHealthLoading(false);
  }, []);

  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  const loadStats = useCallback(async () => {
    setLoading(true);
    try {
      const res = await get<DashboardStats>('/dashboard');
      if (res.success && res.data) setStats(res.data);
    } catch (err) {
      console.error('Failed to load dashboard:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadStats(); loadHealth(); }, [loadStats, loadHealth]);

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 24 }}>
        <Title level={4} style={{ margin: 0, color: '#e0e0e0' }}>控制台</Title>
        <Button icon={<ReloadOutlined />} onClick={() => { loadStats(); loadHealth(); }} size="small">
          刷新
        </Button>
      </div>

      {/* 系统健康状态 */}
      {health && (
        <Card
          size="small"
          style={{ marginBottom: 16, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}
        >
          <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
            {Object.entries(health).map(([key, ok]) => (
              <Tag key={key} color={ok ? 'success' : 'error'} style={{ margin: 0 }}>
                {key === 'api' ? 'API' : key === 'database' ? '数据库' : key === 'redis' ? 'Redis' : key}: {ok ? '正常' : '异常'}
              </Tag>
            ))}
          </div>
        </Card>
      )}

      <Spin spinning={loading}>
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} lg={8}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>活跃策略</span>}
                value={stats?.active_strategies ?? 0}
                prefix={<ThunderboltOutlined style={{ color: '#1677ff' }} />}
                styles={{ content: { color: '#e0e0e0' } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={8}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>持仓数</span>}
                value={stats?.open_positions ?? 0}
                prefix={<PieChartOutlined style={{ color: '#1677ff' }} />}
                styles={{ content: { color: '#e0e0e0' } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={8}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>总盈亏</span>}
                value={stats?.total_pnl ?? 0}
                precision={2}
                prefix={stats && stats.total_pnl >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
                styles={{ content: { color: valueColor(stats?.total_pnl ?? 0) } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={8}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>今日订单</span>}
                value={stats?.today_orders ?? 0}
                prefix={<OrderedListOutlined style={{ color: '#1677ff' }} />}
                styles={{ content: { color: '#e0e0e0' } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={8}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>风控告警</span>}
                value={stats?.risk_alerts ?? 0}
                prefix={<SafetyCertificateOutlined style={{ color: '#faad14' }} />}
                styles={{ content: { color: stats && stats.risk_alerts > 0 ? '#faad14' : '#e0e0e0' } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={8}>
            <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>模拟盘盈亏</span>}
                value={stats?.paper_pnl ?? 0}
                precision={2}
                prefix={<ExperimentOutlined style={{ color: '#1677ff' }} />}
                styles={{ content: { color: valueColor(stats?.paper_pnl ?? 0) } }}
              />
            </Card>
          </Col>
        </Row>
      </Spin>
    </div>
  );
}
