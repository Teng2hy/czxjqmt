'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { Card, Row, Col, Tag, Typography, Spin, Button, Space, Progress, Table, Select, Statistic, Tooltip } from 'antd';
import {
  ReloadOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  WarningOutlined,
  ExclamationCircleOutlined,
  ClockCircleOutlined,
  DatabaseOutlined,
  ApiOutlined,
  CloudServerOutlined,
  BellOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import { get, post } from '@/lib/api-client';

const { Title, Text } = Typography;

interface SystemStatus {
  overall_status: string;
  timestamp: string;
  system: {
    python_version: string;
    platform: string;
    cpu_count: number;
    uptime_seconds: number;
  };
  components: {
    database: Record<string, unknown>;
    circuit_breakers: Record<string, { name: string; state: string; failure_count: number }>;
    alert_stats: { counts: Record<string, number>; total: number; active_rules: number };
    connection_pool: Record<string, unknown>;
    [key: string]: unknown;
  };
  alert_stats: { counts: Record<string, number>; total: number; active_rules: number };
}

interface AlertItem {
  id: string;
  type: string;
  level: string;
  message: string;
  detail: Record<string, unknown>;
  created_at: number;
}

function statusIcon(status: string) {
  switch (status) {
    case 'healthy': case 'closed': return <CheckCircleOutlined style={{ color: '#52c41a' }} />;
    case 'degraded': case 'half_open': return <WarningOutlined style={{ color: '#faad14' }} />;
    case 'unhealthy': case 'open': return <CloseCircleOutlined style={{ color: '#ff4d4f' }} />;
    default: return <ExclamationCircleOutlined style={{ color: '#8c8c8c' }} />;
  }
}

function statusColor(status: string) {
  switch (status) {
    case 'healthy': case 'closed': return '#52c41a';
    case 'degraded': case 'half_open': return '#faad14';
    case 'unhealthy': case 'open': return '#ff4d4f';
    default: return '#8c8c8c';
  }
}

function formatUptime(seconds: number) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  return `${h}h ${m}m ${s}s`;
}

export default function MonitoringPage() {
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [levelFilter, setLevelFilter] = useState<string | undefined>();

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [sysRes, alertRes] = await Promise.all([
        get<SystemStatus>('/monitoring/system'),
        get<AlertItem[]>('/alerting/alerts?limit=30'),
      ]);
      if (sysRes.success && sysRes.data) setSystem(sysRes.data);
      if (alertRes.success && alertRes.data) setAlerts(Array.isArray(alertRes.data) ? alertRes.data : []);
    } catch (err) {
      console.error('Failed to load monitoring:', err);
    }
    setLoading(false);
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const filteredAlerts = levelFilter ? alerts.filter(a => a.level === levelFilter) : alerts;

  const dbStatus = system?.components?.database as Record<string, string> | undefined;
  const poolInfo = system?.components?.connection_pool as Record<string, number> | undefined;
  const circuits = system?.components?.circuit_breakers || {};
  const alertStats = system?.alert_stats || { counts: {}, total: 0, active_rules: 0 };

  const alertColumns = [
    {
      title: '级别', dataIndex: 'level', key: 'level', width: 80,
      render: (v: string) => {
        const map: Record<string, string> = { critical: 'red', error: 'volcano', warning: 'orange', info: 'blue' };
        return <Tag color={map[v] || 'default'}>{v}</Tag>;
      },
    },
    { title: '类型', dataIndex: 'type', key: 'type', width: 140, render: (v: string) => <Tag>{v}</Tag> },
    { title: '消息', dataIndex: 'message', key: 'message', ellipsis: true },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at', width: 160,
      render: (v: number) => v ? new Date(v * 1000).toLocaleString('zh-CN') : '-',
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>系统监控</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={loadData}>刷新</Button>
        </Space>
      </div>

      <Spin spinning={loading}>
        {/* Overall Status */}
        <Card
          size="small"
          style={{ marginBottom: 16, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}
        >
          <Row gutter={16} align="middle">
            <Col span={6}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                {statusIcon(system?.overall_status || '')}
                <span style={{ color: statusColor(system?.overall_status || ''), fontSize: 16, fontWeight: 600 }}>
                  {system?.overall_status === 'healthy' ? '系统正常' : system?.overall_status === 'degraded' ? '部分降级' : system?.overall_status === 'unhealthy' ? '系统异常' : '未知'}
                </span>
              </div>
            </Col>
            <Col span={6}>
              <Text style={{ color: '#8c8c8c', fontSize: 12 }}>
                <ClockCircleOutlined /> 运行时间: {system?.system ? formatUptime(system.system.uptime_seconds) : '--'}
              </Text>
            </Col>
            <Col span={6}>
              <Text style={{ color: '#8c8c8c', fontSize: 12 }}>
                <CloudServerOutlined /> Python {system?.system?.python_version || '--'}
              </Text>
            </Col>
            <Col span={6}>
              <Text style={{ color: '#8c8c8c', fontSize: 12 }}>
                CPU 核心: {system?.system?.cpu_count || '--'}
              </Text>
            </Col>
          </Row>
        </Card>

        {/* Component Cards */}
        <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
          {/* Database */}
          <Col xs={24} sm={12} lg={8}>
            <Card
              title={<span style={{ color: '#e0e0e0', fontSize: 13 }}><DatabaseOutlined /> 数据库</span>}
              size="small"
              style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', height: '100%' }}
              styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a' } }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <span style={{ color: statusColor(dbStatus?.status || ''), fontWeight: 600 }}>
                  {statusIcon(dbStatus?.status || '')} {dbStatus?.status === 'healthy' ? '正常' : dbStatus?.status === 'unhealthy' ? '异常' : '--'}
                </span>
              </div>
              {poolInfo && !poolInfo.error && (
                <div style={{ color: '#8c8c8c', fontSize: 12 }}>
                  <div>连接池: {poolInfo.checked_out}/{poolInfo.size} 使用中</div>
                  <Progress
                    percent={poolInfo.size ? Math.round((poolInfo.checked_out / poolInfo.size) * 100) : 0}
                    size="small"
                    strokeColor="#1677ff"
                    trailColor="#1a2a3a"
                  />
                </div>
              )}
            </Card>
          </Col>

          {/* Circuit Breakers */}
          <Col xs={24} sm={12} lg={8}>
            <Card
              title={<span style={{ color: '#e0e0e0', fontSize: 13 }}><ThunderboltOutlined /> 熔断器</span>}
              size="small"
              style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', height: '100%' }}
              styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a' } }}
            >
              {Object.entries(circuits).map(([key, cb]) => (
                <div key={key} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <span style={{ color: '#8c8c8c', fontSize: 12 }}>
                    {key === 'api' ? 'API' : key === 'order_submission' ? '订单提交' : 'WebSocket'}
                  </span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    {statusIcon(cb.state)}
                    <Tag color={cb.state === 'closed' ? 'success' : cb.state === 'open' ? 'error' : 'warning'} style={{ margin: 0, fontSize: 11 }}>
                      {cb.state}
                    </Tag>
                    <Tooltip title={`重置 ${key}`}>
                      <Button size="small" type="link" onClick={async () => {
                        await post(`/monitoring/circuit-breakers/${key}/reset`);
                        loadData();
                      }} style={{ padding: 0, fontSize: 11 }}>重置</Button>
                    </Tooltip>
                  </div>
                </div>
              ))}
            </Card>
          </Col>

          {/* Alert Stats */}
          <Col xs={24} sm={12} lg={8}>
            <Card
              title={<span style={{ color: '#e0e0e0', fontSize: 13 }}><BellOutlined /> 告警统计</span>}
              size="small"
              style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', height: '100%' }}
              styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a' } }}
            >
              <Row gutter={8}>
                <Col span={8}>
                  <Statistic title={<span style={{ color: '#8c8c8c', fontSize: 11 }}>严重</span>} value={alertStats.counts?.critical || 0} styles={{ content: { color: '#ff4d4f', fontSize: 20 } }} />
                </Col>
                <Col span={8}>
                  <Statistic title={<span style={{ color: '#8c8c8c', fontSize: 11 }}>错误</span>} value={alertStats.counts?.error || 0} styles={{ content: { color: '#ff7a45', fontSize: 20 } }} />
                </Col>
                <Col span={8}>
                  <Statistic title={<span style={{ color: '#8c8c8c', fontSize: 11 }}>警告</span>} value={alertStats.counts?.warning || 0} styles={{ content: { color: '#faad14', fontSize: 20 } }} />
                </Col>
              </Row>
              <div style={{ marginTop: 8, color: '#8c8c8c', fontSize: 11 }}>
                活跃规则: {alertStats.active_rules} | 总计: {alertStats.total}
              </div>
            </Card>
          </Col>
        </Row>

        {/* Exchange Components */}
        <Card
          title={<span style={{ color: '#e0e0e0', fontSize: 14 }}><ApiOutlined /> 交易所连通性</span>}
          size="small"
          style={{ marginBottom: 16, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}
          styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a' } }}
        >
          <Row gutter={[12, 12]}>
            {Object.entries(system?.components || {})
              .filter(([key]) => key.startsWith('exchange_'))
              .map(([key, val]) => {
                const info = val as Record<string, string>;
                return (
                  <Col xs={12} sm={8} lg={6} key={key}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px', background: '#0a1628', borderRadius: 4 }}>
                      {statusIcon(info.status || '')}
                      <div>
                        <div style={{ color: '#e0e0e0', fontSize: 12 }}>{key.replace('exchange_', '').toUpperCase()}</div>
                        <div style={{ color: statusColor(info.status || ''), fontSize: 11 }}>{info.status || 'unknown'}</div>
                      </div>
                    </div>
                  </Col>
                );
              })}
            {Object.keys(system?.components || {}).filter(k => k.startsWith('exchange_')).length === 0 && (
              <Col span={24}><Text style={{ color: '#5a5a5a' }}>暂无交易所连接</Text></Col>
            )}
          </Row>
        </Card>

        {/* Recent Alerts */}
        <Card
          title={<span style={{ color: '#e0e0e0', fontSize: 14 }}><BellOutlined /> 最近告警</span>}
          size="small"
          extra={
            <Select
              placeholder="筛选级别"
              allowClear
              style={{ width: 120 }}
              size="small"
              onChange={setLevelFilter}
            >
              <Select.Option value="critical">严重</Select.Option>
              <Select.Option value="error">错误</Select.Option>
              <Select.Option value="warning">警告</Select.Option>
              <Select.Option value="info">信息</Select.Option>
            </Select>
          }
          style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}
          styles={{ header: { borderBottomColor: 'rgba(255,255,255,0.06)', background: '#0d1b2a' } }}
        >
          <Table
            dataSource={filteredAlerts}
            columns={alertColumns}
            rowKey="id"
            size="small"
            pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
            locale={{ emptyText: '暂无告警' }}
          />
        </Card>
      </Spin>
    </div>
  );
}
