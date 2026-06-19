'use client';

import React, { useEffect, useState } from 'react';
import { ConfigProvider, theme, Layout, Menu, Badge, Tooltip, Drawer, App } from 'antd';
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
  FundProjectionScreenOutlined,
  MonitorOutlined,
  MenuOutlined,
  BgColorsOutlined,
  DollarOutlined,
  ShoppingCartOutlined,
  FundOutlined,
  CodeOutlined,
  ShopOutlined,
  CopyOutlined,
  SwapOutlined,
  RobotOutlined,
  BookOutlined,
  QuestionCircleOutlined,
} from '@ant-design/icons';
import { usePathname, useRouter } from 'next/navigation';
import zhCN from 'antd/locale/zh_CN';
import { NotificationProvider, useNotifications } from '@/components/NotificationProvider';
import { ThemeProvider, useTheme } from '@/components/ThemeProvider';
import { ErrorBoundary } from '@/components/ErrorBoundary';

const { Sider, Content, Header } = Layout;

const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '控制台' },
  { key: '/dashboard/screen', icon: <FundProjectionScreenOutlined />, label: '数据大屏' },
  { key: '/dashboard/market', icon: <BarChartOutlined />, label: '行情数据' },
  { key: '/dashboard/exchanges', icon: <StockOutlined />, label: '交易所' },
  { key: '/dashboard/strategies', icon: <ThunderboltOutlined />, label: '策略管理' },
  { key: '/dashboard/editor', icon: <CodeOutlined />, label: '策略编辑器' },
  { key: '/dashboard/strategy-market', icon: <ShopOutlined />, label: '策略市场' },
  { key: '/dashboard/copy-trade', icon: <CopyOutlined />, label: '复制跟随' },
  { key: '/dashboard/arbitrage', icon: <SwapOutlined />, label: '跨所套利' },
  { key: '/dashboard/trading', icon: <ShoppingCartOutlined />, label: '实盘交易' },
  { key: '/dashboard/backtest', icon: <LineChartOutlined />, label: '回测系统' },
  { key: '/dashboard/paper', icon: <ExperimentOutlined />, label: '模拟盘' },
  { key: '/dashboard/orders', icon: <OrderedListOutlined />, label: '订单管理' },
  { key: '/dashboard/funds', icon: <DollarOutlined />, label: '资金管理' },
  { key: '/dashboard/positions', icon: <PieChartOutlined />, label: '持仓管理' },
  { key: '/dashboard/performance', icon: <FundOutlined />, label: '绩效分析' },
  { key: '/dashboard/risk', icon: <SafetyCertificateOutlined />, label: '风控中心' },
  { key: '/dashboard/assistant', icon: <RobotOutlined />, label: 'AI助手' },
  { key: '/dashboard/docs', icon: <BookOutlined />, label: '文档中心' },
  { key: '/dashboard/monitoring', icon: <MonitorOutlined />, label: '系统监控' },
  { key: '/dashboard/logs', icon: <FileTextOutlined />, label: '日志审计' },
  { key: '/dashboard/settings', icon: <SettingOutlined />, label: '系统设置' },
  { key: '/dashboard/appearance', icon: <BgColorsOutlined />, label: '外观设置' },
];

// Bottom tab items for mobile (core navigation only)
const mobileTabItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '控制台' },
  { key: '/dashboard/trading', icon: <ShoppingCartOutlined />, label: '交易' },
  { key: '/dashboard/positions', icon: <PieChartOutlined />, label: '持仓' },
  { key: '/dashboard/funds', icon: <DollarOutlined />, label: '资金' },
  { key: '/dashboard/more', icon: <MenuOutlined />, label: '更多' },
];

const pageTitleMap: Record<string, string> = {
  '/dashboard': '控制台',
  '/dashboard/screen': '数据大屏',
  '/dashboard/market': '行情数据',
  '/dashboard/exchanges': '交易所',
  '/dashboard/strategies': '策略管理',
  '/dashboard/editor': '策略编辑器',
  '/dashboard/strategy-market': '策略市场',
  '/dashboard/copy-trade': '复制跟随',
  '/dashboard/arbitrage': '跨所套利',
  '/dashboard/trading': '实盘交易',
  '/dashboard/backtest': '回测系统',
  '/dashboard/paper': '模拟盘',
  '/dashboard/orders': '订单管理',
  '/dashboard/funds': '资金管理',
  '/dashboard/positions': '持仓管理',
  '/dashboard/performance': '绩效分析',
  '/dashboard/risk': '风控中心',
  '/dashboard/assistant': 'AI助手',
  '/dashboard/docs': '文档中心',
  '/dashboard/monitoring': '系统监控',
  '/dashboard/logs': '日志审计',
  '/dashboard/settings': '系统设置',
  '/dashboard/appearance': '外观设置',
};

function HeaderNotificationBell() {
  const { notifications } = useNotifications();
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';
  return (
    <Tooltip title={`${notifications.length} 条通知`}>
      <Badge count={notifications.length} size="small" offset={[-2, 2]}>
        <BellOutlined style={{ color: isDark ? '#a0aec0' : '#666', fontSize: 16, cursor: 'pointer' }} />
      </Badge>
    </Tooltip>
  );
}

function DashboardLayoutInner({ children }: { children: React.ReactNode }) {
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';

  const [collapsed, setCollapsed] = useState(false);
  const [isMobile, setIsMobile] = useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  const [mounted, setMounted] = useState(false);

  useEffect(() => { setMounted(true); }, []);

  // Detect mobile screen
  useEffect(() => {
    const checkMobile = () => setIsMobile(window.innerWidth < 768);
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  // Set page title
  useEffect(() => {
    const title = pageTitleMap[pathname] || '玄鲸量化';
    document.title = `${title} - 玄鲸量化交易系统`;
  }, [pathname]);

  const navigateTo = (key: string) => {
    if (key === '/dashboard/more') {
      setMobileDrawerOpen(true);
      return;
    }
    router.push(key);
    setMobileDrawerOpen(false);
  };

  // Theme-specific colors
  const bgColor = isDark ? '#0f1923' : '#f0f2f5';
  const siderBg = isDark ? '#0a1628' : '#001529';
  const headerBg = isDark ? '#0d1b2a' : '#fff';
  const textColor = isDark ? '#e0e0e0' : '#333';
  const subTextColor = isDark ? '#a0aec0' : '#666';
  const borderColor = isDark ? 'rgba(255,255,255,0.06)' : '#f0f0f0';
  const inactiveColor = isDark ? '#8c8c8c' : '#999';

  // Mobile layout
  if (isMobile) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Header
          style={{
            padding: '0 12px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            borderBottom: `1px solid ${borderColor}`,
            height: 48,
            background: headerBg,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <ApiOutlined style={{ fontSize: 18, color: '#1677ff' }} />
            <span style={{ color: textColor, fontSize: 14, fontWeight: 700 }}>玄鲸量化</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <HeaderNotificationBell />
            <span style={{ color: '#52c41a', fontSize: 11 }}>● 运行中</span>
          </div>
        </Header>
        <Content style={{ flex: 1, overflow: 'auto', padding: 12, background: bgColor }}>
          {children}
        </Content>
        {/* Bottom Tab Bar */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-around',
            alignItems: 'center',
            height: 56,
            background: isDark ? '#0a1628' : '#fff',
            borderTop: `1px solid ${borderColor}`,
            position: 'sticky',
            bottom: 0,
            zIndex: 100,
          }}
        >
          {mobileTabItems.map((item) => {
            const isActive = item.key === '/dashboard/more'
              ? !['/dashboard', '/dashboard/market', '/dashboard/orders', '/dashboard/positions'].includes(pathname)
              : pathname === item.key;
            return (
              <div
                key={item.key}
                onClick={() => navigateTo(item.key)}
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  gap: 2,
                  cursor: 'pointer',
                  padding: '4px 0',
                  minWidth: 48,
                }}
              >
                <span style={{ fontSize: 18, color: isActive ? '#1677ff' : inactiveColor }}>
                  {item.icon}
                </span>
                <span style={{ fontSize: 10, color: isActive ? '#1677ff' : inactiveColor }}>
                  {item.label}
                </span>
              </div>
            );
          })}
        </div>
        {/* More Menu Drawer */}
        <Drawer
          title="导航菜单"
          placement="left"
          onClose={() => setMobileDrawerOpen(false)}
          open={mobileDrawerOpen}
          styles={{
            header: { background: siderBg, color: textColor, borderBottomColor: borderColor },
            body: { padding: 0, background: isDark ? '#061020' : '#f5f5f5' },
          }}
          size="default"
        >
          <Menu
            theme={isDark ? 'dark' : 'light'}
            mode="inline"
            selectedKeys={mounted ? [pathname] : []}
            items={menuItems}
            onClick={({ key }) => { router.push(key); setMobileDrawerOpen(false); }}
            style={{ border: 'none' }}
          />
        </Drawer>
      </Layout>
    );
  }

  // Desktop layout
  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        width={220}
        style={{
          borderRight: `1px solid ${borderColor}`,
        }}
      >
        <div
          style={{
            height: 64,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            borderBottom: `1px solid ${borderColor}`,
          }}
        >
          <ApiOutlined style={{ fontSize: 24, color: '#1677ff', marginRight: collapsed ? 0 : 10 }} />
          {!collapsed && (
            <span style={{ color: textColor, fontSize: 16, fontWeight: 700, letterSpacing: 2 }}>
              玄鲸量化
            </span>
          )}
        </div>
        <Menu
          theme={isDark ? 'dark' : 'light'}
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
            borderBottom: `1px solid ${borderColor}`,
            height: 64,
            background: headerBg,
          }}
        >
          <div style={{ color: subTextColor, fontSize: 13 }}>
            玄鲸量化交易系统 V1 — 专业级多交易所自动量化交易平台
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <HeaderNotificationBell />
            <span style={{ color: '#52c41a', fontSize: 12 }}>
              ● 系统运行中
            </span>
            <span style={{ color: subTextColor, fontSize: 12 }}>
              实盘模式: 关闭
            </span>
          </div>
        </Header>
        <Content
          style={{
            padding: 24,
            overflow: 'auto',
            background: bgColor,
          }}
        >
          {children}
        </Content>
      </Layout>
    </Layout>
  );
}

// ConfigProvider wrapper that reads theme from ThemeProvider
function ThemedConfigProvider({ children }: { children: React.ReactNode }) {
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';

  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: isDark ? theme.darkAlgorithm : theme.defaultAlgorithm,
        token: {
          colorPrimary: '#1677ff',
          borderRadius: 6,
          fontSize: 14,
        },
        components: {
          Layout: {
            siderBg: isDark ? '#0a1628' : '#001529',
            headerBg: isDark ? '#0d1b2a' : '#fff',
            bodyBg: isDark ? '#0f1923' : '#f0f2f5',
          },
          Menu: {
            darkItemBg: isDark ? '#0a1628' : undefined,
            darkSubMenuItemBg: isDark ? '#061020' : undefined,
          },
        },
      }}
    >
      <App>{children}</App>
    </ConfigProvider>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <ThemeProvider>
      <ThemedConfigProvider>
        <NotificationProvider>
          <ErrorBoundary>
            <DashboardLayoutInner>{children}</DashboardLayoutInner>
          </ErrorBoundary>
        </NotificationProvider>
      </ThemedConfigProvider>
    </ThemeProvider>
  );
}
