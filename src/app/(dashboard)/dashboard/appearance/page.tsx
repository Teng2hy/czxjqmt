'use client';

import React from 'react';
import {
  Card,
  Switch,
  Select,
  Slider,
  Button,
  Space,
  Divider,
  Tag,
  Typography,
  App,
  Row,
  Col,
  Input,
} from 'antd';
import {
  BgColorsOutlined,
  SyncOutlined,
  CheckOutlined,
  PlusOutlined,
  CloseOutlined,
} from '@ant-design/icons';
import { useTheme, type ThemeMode, type UpDownColor } from '@/components/ThemeProvider';
import { PageWrapper } from '@/components/PageWrapper';

const { Title, Text } = Typography;

export default function AppearancePage() {
  const { message } = App.useApp();
  const {
    preferences,
    setThemeMode,
    setUpDownColor,
    setRefreshInterval,
    setWatchlist,
    setAlertsEnabled,
    resetPreferences,
    upColor,
    downColor,
  } = useTheme();

  const [newSymbol, setNewSymbol] = React.useState('');

  const handleAddSymbol = () => {
    const sym = newSymbol.trim().toUpperCase();
    if (!sym) return;
    if (preferences.watchlist.includes(sym)) {
      message.warning(`${sym} 已在自选列表中`);
      return;
    }
    setWatchlist([...preferences.watchlist, sym]);
    setNewSymbol('');
    message.success(`已添加 ${sym}`);
  };

  const handleRemoveSymbol = (sym: string) => {
    setWatchlist(preferences.watchlist.filter((s) => s !== sym));
  };

  return (
    <PageWrapper>
      <div style={{ maxWidth: 800 }}>
        <Title level={4} style={{ marginBottom: 24 }}>外观与个性化</Title>

        {/* Theme Mode */}
        <Card
          title={<><BgColorsOutlined /> 主题模式</>}
          style={{ marginBottom: 16 }}
          styles={{ header: { borderBottom: '1px solid rgba(255,255,255,0.06)' } }}
        >
          <Row gutter={[16, 16]}>
            <Col span={24}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <Text strong>深色模式</Text>
                  <br />
                  <Text type="secondary">适合暗环境使用，减少视觉疲劳</Text>
                </div>
                <Switch
                  checked={preferences.themeMode === 'dark'}
                  onChange={(checked) => setThemeMode(checked ? 'dark' : 'light')}
                  checkedChildren="暗"
                  unCheckedChildren="亮"
                />
              </div>
            </Col>
          </Row>
        </Card>

        {/* Up/Down Colors */}
        <Card
          title="涨跌颜色配置"
          style={{ marginBottom: 16 }}
          styles={{ header: { borderBottom: '1px solid rgba(255,255,255,0.06)' } }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <div>
              <Text strong>涨跌配色方案</Text>
              <br />
              <Text type="secondary">选择符合您习惯的涨跌颜色表示</Text>
            </div>
            <Select
              value={preferences.upDownColor}
              onChange={(v: UpDownColor) => setUpDownColor(v)}
              style={{ width: 180 }}
              options={[
                { value: 'red_up', label: '红涨绿跌 (中国习惯)' },
                { value: 'green_up', label: '绿涨红跌 (国际习惯)' },
              ]}
            />
          </div>
          <div style={{ display: 'flex', gap: 24, alignItems: 'center' }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{
                width: 48, height: 48, borderRadius: 8,
                background: upColor, display: 'flex', alignItems: 'center',
                justifyContent: 'center', color: '#fff', fontWeight: 700,
              }}>
                涨
              </div>
              <Text type="secondary" style={{ fontSize: 12, marginTop: 4, display: 'block' }}>
                {upColor}
              </Text>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{
                width: 48, height: 48, borderRadius: 8,
                background: downColor, display: 'flex', alignItems: 'center',
                justifyContent: 'center', color: '#fff', fontWeight: 700,
              }}>
                跌
              </div>
              <Text type="secondary" style={{ fontSize: 12, marginTop: 4, display: 'block' }}>
                {downColor}
              </Text>
            </div>
          </div>
        </Card>

        {/* Refresh Interval */}
        <Card
          title="数据刷新频率"
          style={{ marginBottom: 16 }}
          styles={{ header: { borderBottom: '1px solid rgba(255,255,255,0.06)' } }}
        >
          <div style={{ marginBottom: 8 }}>
            <Text strong>自动刷新间隔</Text>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <Slider
              min={5}
              max={60}
              step={5}
              value={preferences.refreshInterval}
              onChange={(v) => setRefreshInterval(v)}
              style={{ flex: 1 }}
              marks={{
                5: '5s',
                10: '10s',
                30: '30s',
                60: '60s',
              }}
            />
            <Tag color="blue">{preferences.refreshInterval}秒</Tag>
          </div>
        </Card>

        {/* Watchlist */}
        <Card
          title="自选交易对"
          style={{ marginBottom: 16 }}
          styles={{ header: { borderBottom: '1px solid rgba(255,255,255,0.06)' } }}
        >
          <div style={{ marginBottom: 12 }}>
            <Space wrap>
              {preferences.watchlist.map((sym) => (
                <Tag
                  key={sym}
                  closable
                  onClose={() => handleRemoveSymbol(sym)}
                  closeIcon={<CloseOutlined />}
                  color="blue"
                >
                  {sym}
                </Tag>
              ))}
            </Space>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <Input
              placeholder="输入交易对，如 BTC/USDT"
              value={newSymbol}
              onChange={(e) => setNewSymbol(e.target.value)}
              onPressEnter={handleAddSymbol}
              style={{ flex: 1 }}
            />
            <Button icon={<PlusOutlined />} onClick={handleAddSymbol}>
              添加
            </Button>
          </div>
        </Card>

        {/* Alert Settings */}
        <Card
          title="告警设置"
          style={{ marginBottom: 16 }}
          styles={{ header: { borderBottom: '1px solid rgba(255,255,255,0.06)' } }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <Text strong>启用前端告警通知</Text>
              <br />
              <Text type="secondary">风控触发、系统异常等事件的前端弹窗通知</Text>
            </div>
            <Switch
              checked={preferences.alertsEnabled}
              onChange={(checked) => setAlertsEnabled(checked)}
            />
          </div>
        </Card>

        <Divider />

        {/* Reset */}
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <Button
            icon={<SyncOutlined />}
            onClick={() => {
              resetPreferences();
              message.success('已恢复默认设置');
            }}
          >
            恢复默认设置
          </Button>
        </div>
      </div>
    </PageWrapper>
  );
}
