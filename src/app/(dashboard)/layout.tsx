'use client';

import React, { useEffect, useState } from 'react';
import { ConfigProvider, theme, Layout, Menu, Badge, Tooltip } from 'antd';
import {
  DashboardOutlined,
  StockOutlined,
  ApiOutlined,
  ThunderboltOutlined,
  LineChartOutlined,
  ExperimentOutlined,
  OrderedListOutlined,
  PieChartOutlined,
  SafetyCertificateOutlined,
  FileTextOutlined,
  SettingOutlined,
  BarChartOutlined,
  BellOutlined,
} from '@ant-design/icons';
import { usePathname, useRouter } from 'next/navigation';
import zhCN from 'antd/locale/zh_CN';
import { NotificationProvider, useNotifications } from '@/components/NotificationProvider';

const { Sider, Content, Header } = Layout;

const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '控制台' },
  { key: '/dashboard/market', icon: <BarChartOutlined />, label: '行情数据' },
  { key: '/dashboard/exchanges', icon: <StockOutlined />, label: '交易所' },
  { key: '/dashboard/strategies', icon: <ThunderboltOutlined />, label: '策略管理' },
  { key: '/dashboard/backtest', icon: <LineChartOutlined />, label: '回测系统' },
  { key: '/dashboard/paper', icon: <ExperimentOutlined />, label: '模拟盘' },
  { key: '/dashboard/orders', icon: <OrderedListOutlined />, label: '订单管理' },
  { key: '/dashboard/positions', icon: <PieChartOutlined />, label: '持仓管理' },
  { key: '/dashboard/risk', icon: <SafetyCertificateOutlined />, label: '风控中心' },
  { key: '/dashboard/logs', icon: <FileTextOutlined />, label: '日志审计' },
  { key: '/dashboard/settings', icon: <SettingOutlined />, label: '系统设置' },
];

const pageTitleMap: Record<string, string> = {
  '/dashboard': '控制台',
  '/dashboard/market': '行情数据',
  '/dashboard/exchanges': '交易所',
  '/dashboard/strategies': '策略管理',
  '/dashboard/backtest': '回测系统',
  '/dashboard/paper': '模拟盘',
  '/dashboard/orders': '订单管理',
  '/dashboard/positions': '持仓管理',
  '/dashboard/risk': '风控中心',
  '/dashboard/logs': '日志审计',
  '/dashboard/settings': '系统设置',
};

function HeaderNotificationBell() {
  const { notifications } = useNotifications();
  return (
    <Tooltip title={`${notifications.length} 条通知`}>
      <Badge count={notifications.length} size="small" offset={[-2, 2]}>
        <BellOutlined style={{ color: '#a0aec0', fontSize: 16, cursor: 'pointer' }} />
      </Badge>
    </Tooltip>
  );
}

function DashboardLayoutInner({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  const [mounted, setMounted] = useState(false);

  useEffect(() => { setMounted(true); }, []);

  // Set page title
  useEffect(() => {
    const title = pageTitleMap[pathname] || '玄鲸量化';
    document.title = `${title} - 玄鲸量化交易系统`;
  }, [pathname]);

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        width={220}
        style={{
          borderRight: '1px solid rgba(255,255,255,0.06)',
        }}
      >
        <div
          style={{
            height: 64,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            borderBottom: '1px solid rgba(255,255,255,0.06)',
          }}
        >
          <ApiOutlined style={{ fontSize: 24, color: '#1677ff', marginRight: collapsed ? 0 : 10 }} />
          {!collapsed && (
            <span style={{ color: '#e0e0e0', fontSize: 16, fontWeight: 700, letterSpacing: 2 }}>
              玄鲸量化
            </span>
          )}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={mounted ? [pathname] : []}
          items={menuItems}
          onClick={({ key }) => router.push(key)}
          style={{ border: 'none', marginTop: 8 }}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            padding: '0 24px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            borderBottom: '1px solid rgba(255,255,255,0.06)',
            height: 64,
          }}
        >
          <div style={{ color: '#a0aec0', fontSize: 13 }}>
            玄鲸量化交易系统 V1 — 专业级多交易所自动量化交易平台
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <HeaderNotificationBell />
            <span style={{ color: '#52c41a', fontSize: 12 }}>
              ● 系统运行中
            </span>
            <span style={{ color: '#a0aec0', fontSize: 12 }}>
              实盘模式: 关闭
            </span>
          </div>
        </Header>
        <Content
          style={{
            padding: 24,
            overflow: 'auto',
          }}
        >
          {children}
        </Content>
      </Layout>
    </Layout>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: '#1677ff',
          borderRadius: 6,
          fontSize: 14,
        },
        components: {
          Layout: {
            siderBg: '#0a1628',
            headerBg: '#0d1b2a',
            bodyBg: '#0f1923',
          },
          Menu: {
            darkItemBg: '#0a1628',
            darkSubMenuItemBg: '#061020',
          },
        },
      }}
    >
      <NotificationProvider>
        <DashboardLayoutInner>{children}</DashboardLayoutInner>
      </NotificationProvider>
    </ConfigProvider>
  );
}
