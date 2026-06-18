import type { Metadata } from 'next';
import { Inspector } from 'react-dev-inspector';
import './globals.css';

export const metadata: Metadata = {
  title: {
    default: '玄鲸量化交易系统',
    template: '%s | 玄鲸量化',
  },
  description: '专业级多交易所加密货币自动量化交易平台',
  keywords: ['量化交易', '加密货币', '自动交易', '风控', '回测'],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const isDev = process.env.COZE_PROJECT_ENV === 'DEV';

  return (
    <html lang="zh-CN" data-theme="dark">
      <body className={`antialiased`}>
        {isDev && <Inspector />}
        {children}
      </body>
    </html>
  );
}
