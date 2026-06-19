'use client';

import React, { useEffect, useState, useCallback, useRef } from 'react';
import {
  Card, Typography, Select, Space, Button, Statistic, Row, Col, Tag,
  message,
} from 'antd';
import {
  ReloadOutlined, CaretUpOutlined, CaretDownOutlined,
} from '@ant-design/icons';
import type { Ticker, Kline } from '@/types';
import { get, post } from '@/lib/api-client';

const { Title } = Typography;

const SYMBOLS = [
  'BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'DOGE/USDT',
  'XRP/USDT', 'ADA/USDT', 'AVAX/USDT', 'DOT/USDT',
];

const TIMEFRAMES = [
  { value: '1m', label: '1分钟' },
  { value: '5m', label: '5分钟' },
  { value: '15m', label: '15分钟' },
  { value: '1h', label: '1小时' },
  { value: '4h', label: '4小时' },
  { value: '1d', label: '1天' },
];

export default function MarketPage() {
  const [symbol, setSymbol] = useState('BTC/USDT');
  const [timeframe, setTimeframe] = useState('1h');
  const [ticker, setTicker] = useState<Ticker | null>(null);
  const [klines, setKlines] = useState<Kline[]>([]);
  const [loading, setLoading] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const fetchTicker = useCallback(async () => {
    const res = await get<Ticker>(`/market/ticker?exchange_slug=gate&symbol=${encodeURIComponent(symbol)}`);
    if (res.success && res.data) {
      setTicker(res.data);
    }
  }, [symbol]);

  const fetchKlines = useCallback(async () => {
    setLoading(true);
    const res = await get<Kline[]>(
      `/market/klines?exchange_slug=gate&symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}&limit=200`
    );
    if (res.success && res.data) {
      setKlines(res.data);
      drawChart(res.data);
    }
    setLoading(false);
  }, [symbol, timeframe]);

  useEffect(() => { fetchTicker(); }, [fetchTicker]);
  useEffect(() => { fetchKlines(); }, [fetchKlines]);

  // Auto-refresh ticker
  useEffect(() => {
    const timer = setInterval(fetchTicker, 5000);
    return () => clearInterval(timer);
  }, [fetchTicker]);

  const drawChart = (data: Kline[]) => {
    const canvas = canvasRef.current;
    if (!canvas || data.length === 0) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const width = rect.width;
    const height = rect.height;
    const padding = { top: 20, right: 60, bottom: 30, left: 10 };
    const chartW = width - padding.left - padding.right;
    const chartH = height - padding.top - padding.bottom;

    // Clear
    ctx.clearRect(0, 0, width, height);

    // Calculate price range
    const closes = data.map(k => parseFloat(k.close));
    const highs = data.map(k => parseFloat(k.high));
    const lows = data.map(k => parseFloat(k.low));
    const volumes = data.map(k => parseFloat(k.volume));

    const maxPrice = Math.max(...highs);
    const minPrice = Math.min(...lows);
    const priceRange = maxPrice - minPrice || 1;
    const maxVol = Math.max(...volumes) || 1;

    const barWidth = chartW / data.length;

    // Draw grid lines
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = padding.top + (chartH * i) / 4;
      ctx.beginPath();
      ctx.moveTo(padding.left, y);
      ctx.lineTo(width - padding.right, y);
      ctx.stroke();

      // Price labels
      const price = maxPrice - (priceRange * i) / 4;
      ctx.fillStyle = '#8c8c8c';
      ctx.font = '11px monospace';
      ctx.textAlign = 'left';
      ctx.fillText(price.toFixed(2), width - padding.right + 5, y + 4);
    }

    // Draw candlesticks
    data.forEach((k, i) => {
      const x = padding.left + i * barWidth + barWidth / 2;
      const open = parseFloat(k.open);
      const close = parseFloat(k.close);
      const high = parseFloat(k.high);
      const low = parseFloat(k.low);
      const vol = parseFloat(k.volume);

      const isUp = close >= open;
      const color = isUp ? '#52c41a' : '#ff4d4f';

      // Volume bar
      const volH = (vol / maxVol) * chartH * 0.15;
      ctx.fillStyle = isUp ? 'rgba(82,196,26,0.15)' : 'rgba(255,77,79,0.15)';
      ctx.fillRect(x - barWidth * 0.4, padding.top + chartH - volH, barWidth * 0.8, volH);

      // Wick
      const highY = padding.top + ((maxPrice - high) / priceRange) * chartH;
      const lowY = padding.top + ((maxPrice - low) / priceRange) * chartH;
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, highY);
      ctx.lineTo(x, lowY);
      ctx.stroke();

      // Body
      const bodyTop = padding.top + ((maxPrice - Math.max(open, close)) / priceRange) * chartH;
      const bodyBottom = padding.top + ((maxPrice - Math.min(open, close)) / priceRange) * chartH;
      const bodyHeight = Math.max(bodyBottom - bodyTop, 1);
      ctx.fillStyle = color;
      ctx.fillRect(x - barWidth * 0.35, bodyTop, barWidth * 0.7, bodyHeight);
    });

    // Draw MA20 line
    if (closes.length >= 20) {
      ctx.strokeStyle = '#faad14';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      let started = false;
      for (let i = 19; i < closes.length; i++) {
        const ma20 = closes.slice(i - 19, i + 1).reduce((a, b) => a + b, 0) / 20;
        const x = padding.left + i * barWidth + barWidth / 2;
        const y = padding.top + ((maxPrice - ma20) / priceRange) * chartH;
        if (!started) {
          ctx.moveTo(x, y);
          started = true;
        } else {
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
    }
  };

  const handleFetchNewKlines = async () => {
    setLoading(true);
    const res = await post('/market/klines/fetch', {
      exchange_slug: 'gate',
      symbol,
      timeframe,
      limit: 200,
    });
    if (res.success) {
      message.success('K线数据已更新');
      fetchKlines();
    }
    setLoading(false);
  };

  const changePct = ticker?.change24h || 0;
  const isUp = changePct >= 0;

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <Title level={4} style={{ color: '#e0e0e0', margin: 0 }}>行情数据</Title>
        <Space>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => { fetchTicker(); fetchKlines(); }}
          >
            刷新
          </Button>
        </Space>
      </div>

      {/* Ticker Stats */}
      {ticker && (
        <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}>
          <Row gutter={32}>
            <Col>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>最新价</span>}
                value={ticker.last}
                precision={2}
                styles={{ content: { color: isUp ? '#52c41a' : '#ff4d4f', fontSize: 28, fontWeight: 700 } }}
                prefix={isUp ? <CaretUpOutlined /> : <CaretDownOutlined />}
                suffix="USDT"
              />
            </Col>
            <Col>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>24h涨跌</span>}
                value={changePct}
                precision={2}
                styles={{ content: { color: isUp ? '#52c41a' : '#ff4d4f' } }}
                suffix="%"
              />
            </Col>
            <Col>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>24h最高</span>}
                value={ticker.high24h}
                precision={2}
                styles={{ content: { color: '#e0e0e0' } }}
              />
            </Col>
            <Col>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>24h最低</span>}
                value={ticker.low24h}
                precision={2}
                styles={{ content: { color: '#e0e0e0' } }}
              />
            </Col>
            <Col>
              <Statistic
                title={<span style={{ color: '#8c8c8c' }}>24h成交量</span>}
                value={ticker.volume24h}
                precision={2}
                styles={{ content: { color: '#e0e0e0' } }}
              />
            </Col>
          </Row>
        </Card>
      )}

      {/* Controls */}
      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)', marginBottom: 16 }}>
        <Space>
          <Select
            value={symbol}
            onChange={setSymbol}
            style={{ width: 160 }}
            options={SYMBOLS.map(s => ({ value: s, label: s }))}
          />
          <Select
            value={timeframe}
            onChange={setTimeframe}
            style={{ width: 100 }}
            options={TIMEFRAMES}
          />
          <Button loading={loading} onClick={handleFetchNewKlines}>
            更新K线
          </Button>
          <Tag color="orange" style={{ marginLeft: 8 }}>MA20</Tag>
        </Space>
      </Card>

      {/* Chart */}
      <Card style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.08)' }}>
        <canvas
          ref={canvasRef}
          style={{ width: '100%', height: 480, display: 'block' }}
        />
        <div style={{ color: '#8c8c8c', fontSize: 12, marginTop: 8, textAlign: 'center' }}>
          {klines.length > 0 ? `${klines.length} 根K线 · ${symbol} · ${timeframe}` : '暂无数据'}
        </div>
      </Card>
    </div>
  );
}
