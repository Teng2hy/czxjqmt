'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Row, Col, Tag, Button, Input, Select, Space, Modal, Statistic, Empty, Spin, Typography, Divider } from 'antd';
import { SearchOutlined, DownloadOutlined } from '@ant-design/icons';
import { get, post } from '@/lib/api-client';
import { useUpDownColors } from '@/components/ThemeProvider';

const { Title, Text, Paragraph } = Typography;

interface MarketStrategy {
  id: string;
  name: string;
  type: string;
  status: string;
  description?: string;
  return_pct?: number;
  win_rate?: number;
  max_drawdown_pct?: number;
  subscriber_count?: number;
  tags?: string[];
  author?: string;
  created_at?: string;
}

const TYPE_COLORS: Record<string, string> = {
  grid: 'cyan',
  macd: 'blue',
  rsi: 'orange',
  bollinger: 'purple',
  ma_cross: 'green',
  trend_pullback_vwap_atr: 'gold',
  custom: 'default',
};

const TYPE_LABELS: Record<string, string> = {
  grid: '网格策略',
  macd: 'MACD策略',
  rsi: 'RSI策略',
  bollinger: '布林带策略',
  ma_cross: '均线交叉',
  trend_pullback_vwap_atr: '趋势回踩VWAP ATR',
  custom: '自定义策略',
};

export default function StrategyMarketPage() {
  const [strategies, setStrategies] = useState<MarketStrategy[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState<string | undefined>(undefined);
  const [sortBy, setSortBy] = useState<string>('latest');
  const [detailModal, setDetailModal] = useState<MarketStrategy | null>(null);
  const [subscribing, setSubscribing] = useState(false);
  const { upColor, downColor } = useUpDownColors();

  const fetchStrategies = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (typeFilter) params.set('type', typeFilter);
    params.set('sort', sortBy);
    const res = await get<MarketStrategy[]>(`/strategy-market?${params.toString()}`);
    if (res.success && res.data) {
      setStrategies(Array.isArray(res.data) ? res.data : []);
    }
    setLoading(false);
  }, [search, typeFilter, sortBy]);

  useEffect(() => { fetchStrategies(); }, [fetchStrategies]);

  const handleSubscribe = async (strategyId: string) => {
    setSubscribing(true);
    const res = await post('/strategy-market/subscribe', { strategy_id: strategyId });
    if (res.success) {
      setDetailModal(null);
      fetchStrategies();
    }
    setSubscribing(false);
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <Title level={4} style={{ margin: 0, color: '#e0e0e0' }}>策略市场</Title>
        <Space>
          <Input
            prefix={<SearchOutlined />}
            placeholder="搜索策略"
            value={search}
            onChange={e => setSearch(e.target.value)}
            style={{ width: 200, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.15)' }}
            allowClear
          />
          <Select
            placeholder="策略类型"
            value={typeFilter}
            onChange={setTypeFilter}
            allowClear
            style={{ width: 140 }}
            options={Object.entries(TYPE_LABELS).map(([k, v]) => ({ value: k, label: v }))}
          />
          <Select
            value={sortBy}
            onChange={setSortBy}
            style={{ width: 120 }}
            options={[
              { value: 'latest', label: '最新' },
              { value: 'return', label: '收益率' },
              { value: 'win_rate', label: '胜率' },
              { value: 'subscribers', label: '使用量' },
            ]}
          />
        </Space>
      </div>

      <Spin spinning={loading}>
        {strategies.length === 0 && !loading ? (
          <Empty description="暂无策略" />
        ) : (
          <Row gutter={[16, 16]}>
            {strategies.map((s) => (
              <Col xs={24} sm={12} lg={8} xl={6} key={s.id}>
                <Card
                  hoverable
                  style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', height: '100%' }}
                  styles={{ body: { padding: 16 } }}
                  onClick={() => setDetailModal(s)}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                    <Tag color={TYPE_COLORS[s.type as string] || 'default'}>{TYPE_LABELS[s.type as string] || s.type}</Tag>
                    {s.status === 'published' && <Tag color="green">已发布</Tag>}
                  </div>
                  <Title level={5} style={{ color: '#e0e0e0', margin: '4px 0 8px', fontSize: 15 }} ellipsis>{s.name}</Title>
                  <Paragraph style={{ color: '#8c8c8c', fontSize: 12, marginBottom: 12, minHeight: 36 }} ellipsis={{ rows: 2 }}>
                    {s.description || '暂无描述'}
                  </Paragraph>
                  <Row gutter={8}>
                    <Col span={8}>
                      <Statistic
                        title={<span style={{ fontSize: 11, color: '#8c8c8c' }}>收益率</span>}
                        value={s.return_pct ?? 0}
                        precision={1}
                        suffix="%"
                        styles={{ content: { color: (s.return_pct ?? 0) >= 0 ? upColor : downColor, fontSize: 14 } }}
                      />
                    </Col>
                    <Col span={8}>
                      <Statistic
                        title={<span style={{ fontSize: 11, color: '#8c8c8c' }}>胜率</span>}
                        value={s.win_rate ?? 0}
                        precision={1}
                        suffix="%"
                        styles={{ content: { color: '#e0e0e0', fontSize: 14 } }}
                      />
                    </Col>
                    <Col span={8}>
                      <Statistic
                        title={<span style={{ fontSize: 11, color: '#8c8c8c' }}>使用</span>}
                        value={s.subscriber_count ?? 0}
                        styles={{ content: { color: '#e0e0e0', fontSize: 14 } }}
                      />
                    </Col>
                  </Row>
                </Card>
              </Col>
            ))}
          </Row>
        )}
      </Spin>

      {/* Strategy detail modal */}
      <Modal
        title={<span style={{ color: '#e0e0e0' }}>{detailModal?.name}</span>}
        open={!!detailModal}
        onCancel={() => setDetailModal(null)}
        width={680}
        footer={[
          <Button key="close" onClick={() => setDetailModal(null)}>关闭</Button>,
          <Button key="subscribe" type="primary" icon={<DownloadOutlined />} loading={subscribing} onClick={() => detailModal && handleSubscribe(detailModal.id)}>
            订阅策略
          </Button>,
        ]}
        styles={{ body: { background: '#0f1923' }, header: { background: '#0d1b2a', borderBottom: '1px solid rgba(255,255,255,0.08)' } }}
      >
        {detailModal && (
          <div>
            <Space style={{ marginBottom: 16 }}>
              <Tag color={TYPE_COLORS[detailModal.type as string] || 'default'}>{TYPE_LABELS[detailModal.type as string] || detailModal.type}</Tag>
              {detailModal.status === 'published' && <Tag color="green">已发布</Tag>}
            </Space>
            <Paragraph style={{ color: '#8c8c8c' }}>
              {detailModal.description || '暂无描述'}
            </Paragraph>
            <Divider style={{ borderColor: 'rgba(255,255,255,0.06)' }} />
            <Row gutter={16}>
              <Col span={6}>
                <Statistic title="收益率" value={detailModal.return_pct ?? 0} precision={2} suffix="%" styles={{ content: { color: (detailModal.return_pct ?? 0) >= 0 ? upColor : downColor, fontSize: 18 } }} />
              </Col>
              <Col span={6}>
                <Statistic title="胜率" value={detailModal.win_rate ?? 0} precision={1} suffix="%" styles={{ content: { color: '#e0e0e0', fontSize: 18 } }} />
              </Col>
              <Col span={6}>
                <Statistic title="最大回撤" value={detailModal.max_drawdown_pct ?? 0} precision={1} suffix="%" styles={{ content: { color: downColor, fontSize: 18 } }} />
              </Col>
              <Col span={6}>
                <Statistic title="订阅人数" value={detailModal.subscriber_count ?? 0} styles={{ content: { color: '#e0e0e0', fontSize: 18 } }} />
              </Col>
            </Row>
            <Divider style={{ borderColor: 'rgba(255,255,255,0.06)' }} />
            <Title level={5} style={{ color: '#e0e0e0' }}>适用场景</Title>
            <Paragraph style={{ color: '#8c8c8c' }}>
              该策略适用于{TYPE_LABELS[detailModal.type as string] || detailModal.type}类交易场景，建议在充分回测后使用。
            </Paragraph>
          </div>
        )}
      </Modal>
    </div>
  );
}
