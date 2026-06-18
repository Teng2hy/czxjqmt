/**
 * 策略模板定义
 * 参数化策略模板，策略层不关心交易所差异
 */

import type { StrategyTemplate, StrategyType } from '@/types';

export const strategyTemplates: Record<StrategyType, StrategyTemplate> = {
  grid: {
    type: 'grid',
    name: '网格策略',
    description: '在价格区间内按网格自动低买高卖，适合震荡行情',
    defaultParams: {
      gridCount: 10,
      upperPrice: 0,
      lowerPrice: 0,
      totalInvestment: 1000,
    },
    paramSchema: [
      { key: 'gridCount', label: '网格数量', type: 'number', default: 10, required: true },
      { key: 'upperPrice', label: '上限价格', type: 'number', default: 0, required: true },
      { key: 'lowerPrice', label: '下限价格', type: 'number', default: 0, required: true },
      { key: 'totalInvestment', label: '总投资额', type: 'number', default: 1000, required: true },
    ],
  },
  macd: {
    type: 'macd',
    name: 'MACD策略',
    description: '基于MACD金叉死叉信号交易，适合趋势行情',
    defaultParams: {
      fastPeriod: 12,
      slowPeriod: 26,
      signalPeriod: 9,
      positionSize: 0.1,
    },
    paramSchema: [
      { key: 'fastPeriod', label: '快线周期', type: 'number', default: 12, required: true },
      { key: 'slowPeriod', label: '慢线周期', type: 'number', default: 26, required: true },
      { key: 'signalPeriod', label: '信号线周期', type: 'number', default: 9, required: true },
      { key: 'positionSize', label: '仓位比例', type: 'number', default: 0.1, required: true },
    ],
  },
  rsi: {
    type: 'rsi',
    name: 'RSI策略',
    description: '基于RSI超买超卖信号交易',
    defaultParams: {
      period: 14,
      overbought: 70,
      oversold: 30,
      positionSize: 0.1,
    },
    paramSchema: [
      { key: 'period', label: 'RSI周期', type: 'number', default: 14, required: true },
      { key: 'overbought', label: '超买阈值', type: 'number', default: 70, required: true },
      { key: 'oversold', label: '超卖阈值', type: 'number', default: 30, required: true },
      { key: 'positionSize', label: '仓位比例', type: 'number', default: 0.1, required: true },
    ],
  },
  bollinger: {
    type: 'bollinger',
    name: '布林带策略',
    description: '基于布林带突破信号交易',
    defaultParams: {
      period: 20,
      stdDev: 2,
      positionSize: 0.1,
    },
    paramSchema: [
      { key: 'period', label: '周期', type: 'number', default: 20, required: true },
      { key: 'stdDev', label: '标准差倍数', type: 'number', default: 2, required: true },
      { key: 'positionSize', label: '仓位比例', type: 'number', default: 0.1, required: true },
    ],
  },
  custom: {
    type: 'custom',
    name: '自定义策略',
    description: '自定义策略代码，完全灵活控制',
    defaultParams: {},
    paramSchema: [],
  },
};
