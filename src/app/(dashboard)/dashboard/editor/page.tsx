'use client';

import React, { useEffect, useState, useCallback, useRef } from 'react';
import { Card, Button, Space, Input, Select, Tabs, Drawer, Tag, Modal, Form, Tooltip, Spin, Empty, Descriptions, App } from 'antd';
import { SaveOutlined, PlayCircleOutlined, CheckCircleOutlined, PlusOutlined, HistoryOutlined, FolderOutlined, CodeOutlined, SettingOutlined, ReloadOutlined } from '@ant-design/icons';
import dynamic from 'next/dynamic';
import type { Strategy, StrategyType } from '@/types';
import { get, post, put } from '@/lib/api-client';

// Dynamic import Monaco Editor (no SSR)
const MonacoEditor = dynamic(() => import('@monaco-editor/react').then(mod => mod.default), { ssr: false });

const { TextArea } = Input;

const DEFAULT_CODE = `from strategies.custom_sdk import BaseStrategy, SignalSide, OrderType, OrderIntent, BarData

class MyStrategy(BaseStrategy):
    """My custom strategy — edit this template!"""
    STRATEGY_NAME = "My Custom Strategy"
    STRATEGY_DESCRIPTION = "A custom strategy template"
    STRATEGY_VERSION = "1.0.0"

    def on_init(self):
        self.log("Strategy initialized")
        self.period = self.params.get("period", 20)

    def on_bar(self, bar: BarData):
        # Calculate SMA
        sma_values = self.sma(self.period)
        if len(sma_values) < 2:
            return
        
        current_sma = sma_values[-1]
        prev_sma = sma_values[-2]
        
        # Golden cross: price crosses above SMA
        if bar.close > current_sma and self.last_bar and self.last_bar.close <= prev_sma:
            self.emit_signal(OrderIntent(
                symbol="BTC/USDT",
                side=SignalSide.BUY,
                order_type=OrderType.MARKET,
                amount=0.001,
            ))
            self.log(f"Golden cross at {bar.close:.2f}")
        
        # Death cross: price crosses below SMA
        elif bar.close < current_sma and self.last_bar and self.last_bar.close >= prev_sma:
            self.emit_signal(OrderIntent(
                symbol="BTC/USDT",
                side=SignalSide.SELL,
                order_type=OrderType.MARKET,
                amount=0.001,
            ))
            self.log(f"Death cross at {bar.close:.2f}")

    def on_stop(self):
        self.log("Strategy stopped")
`;

const TEMPLATE_MAP: Record<string, string> = {
  grid: '网格策略',
  macd: 'MACD策略',
  rsi: 'RSI策略',
  bollinger: '布林带策略',
  ma_cross: '均线交叉',
  trend_pullback_vwap_atr: '趋势回踩VWAP ATR',
  custom: '自定义策略',
};

interface StrategyVersion {
  id: string;
  version: number;
  change_note: string | null;
  created_at: string | null;
}

interface ValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

interface SandboxResult {
  signals: Array<Record<string, unknown>>;
  logs: string[];
  errors: string[];
  execution_time_ms: number;
}

export default function StrategyEditorPage() {
  const { message } = App.useApp();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [loading, setLoading] = useState(false);
  const [currentId, setCurrentId] = useState<string | null>(null);
  const [code, setCode] = useState(DEFAULT_CODE);
  const [name, setName] = useState('My Custom Strategy');
  const [description, setDescription] = useState('');
  const [strategyType, setStrategyType] = useState<string>('custom');
  const [paramsJson, setParamsJson] = useState('{}');
  const [saving, setSaving] = useState(false);
  const [validating, setValidating] = useState(false);
  const [running, setRunning] = useState(false);
  const [validationResult, setValidationResult] = useState<ValidationResult | null>(null);
  const [sandboxResult, setSandboxResult] = useState<SandboxResult | null>(null);
  const [versions, setVersions] = useState<StrategyVersion[]>([]);
  const [versionDrawerOpen, setVersionDrawerOpen] = useState(false);
  const [newStrategyModalOpen, setNewStrategyModalOpen] = useState(false);
  const [editorReady, setEditorReady] = useState(false);
  const autoSaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchStrategies = useCallback(async () => {
    setLoading(true);
    const res = await get<Strategy[]>('/strategies');
    if (res.success && res.data) {
      setStrategies(Array.isArray(res.data) ? res.data : []);
    }
    setLoading(false);
  }, []);

  useEffect(() => { fetchStrategies(); }, [fetchStrategies]);

  // Auto-save with debounce
  const handleCodeChange = (value: string | undefined) => {
    const newCode = value || '';
    setCode(newCode);
    if (autoSaveTimer.current) clearTimeout(autoSaveTimer.current);
    if (currentId) {
      autoSaveTimer.current = setTimeout(() => {
        handleSave(true);
      }, 3000);
    }
  };

  const loadStrategy = async (id: string) => {
    const res = await get<{ id: string; name: string; type: string; code: string; params_json: Record<string, unknown>; version: number; versions: StrategyVersion[] }>(`/strategy-editor/${id}/code`);
    if (res.success && res.data) {
      setCurrentId(id);
      setCode(res.data.code || DEFAULT_CODE);
      setName(res.data.name);
      setStrategyType(res.data.type);
      setParamsJson(JSON.stringify(res.data.params_json || {}, null, 2));
      setVersions(Array.isArray(res.data.versions) ? res.data.versions : []);
      setValidationResult(null);
      setSandboxResult(null);
    }
  };

  const handleSave = async (silent = false) => {
    setSaving(true);
    try {
      if (currentId) {
        const res = await put(`/strategy-editor/${currentId}`, {
          code,
          name,
          description,
          params_json: JSON.parse(paramsJson || '{}'),
          change_note: `Auto-save v${new Date().toLocaleTimeString()}`,
        });
        if (res.success) {
          if (!silent) message.success('保存成功');
        } else {
          if (!silent) message.error(res.error || '保存失败');
        }
      } else {
        const res = await post('/strategy-editor/save', {
          name,
          description,
          type: strategyType,
          code,
          params_json: JSON.parse(paramsJson || '{}'),
        });
        if (res.success && res.data) {
          setCurrentId((res.data as Record<string, string>).id);
          if (!silent) message.success('策略已保存');
          fetchStrategies();
        } else {
          if (!silent) message.error(res.error || '保存失败');
        }
      }
    } catch {
      if (!silent) message.error('保存出错');
    }
    setSaving(false);
  };

  const handleValidate = async () => {
    setValidating(true);
    const res = await post<ValidationResult>('/strategy-editor/validate', { code });
    if (res.success && res.data) {
      setValidationResult(res.data);
      if (res.data.valid) {
        message.success('代码验证通过');
      } else {
        message.error(`发现 ${res.data.errors.length} 个错误`);
      }
    }
    setValidating(false);
  };

  const handleSandboxRun = async () => {
    setRunning(true);
    // Generate sample bar data for testing
    const sampleBars = Array.from({ length: 100 }, (_, i) => ({
      timestamp: Date.now() / 1000 - (100 - i) * 3600,
      open: 30000 + Math.random() * 1000,
      high: 30500 + Math.random() * 1000,
      low: 29500 + Math.random() * 1000,
      close: 30000 + Math.random() * 1000,
      volume: 100 + Math.random() * 500,
    }));

    const res = await post<SandboxResult>('/strategy-editor/sandbox', {
      code,
      params: JSON.parse(paramsJson || '{}'),
      bars: sampleBars,
    });
    if (res.success && res.data) {
      setSandboxResult(res.data);
      if (res.data.errors.length > 0) {
        message.error(`执行出错: ${res.data.errors[0]}`);
      } else if (res.data.signals.length > 0) {
        message.success(`生成 ${res.data.signals.length} 个交易信号`);
      } else {
        message.info('执行完成，无信号生成');
      }
    }
    setRunning(false);
  };

  const loadVersion = async (versionId: string) => {
    if (!currentId) return;
    const res = await get<{ code: string; params_json: Record<string, unknown>; version: number }>(`/strategy-editor/${currentId}/versions/${versionId}`);
    if (res.success && res.data) {
      setCode(res.data.code || DEFAULT_CODE);
      setParamsJson(JSON.stringify(res.data.params_json || {}, null, 2));
      message.info(`已加载版本 v${res.data.version}`);
      setVersionDrawerOpen(false);
    }
  };

  return (
    <div style={{ height: 'calc(100vh - 120px)', display: 'flex', flexDirection: 'column' }}>
      {/* Top toolbar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexShrink: 0 }}>
        <Space>
          <Input
            value={name}
            onChange={e => setName(e.target.value)}
            style={{ width: 240, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.15)', color: '#e0e0e0' }}
            placeholder="策略名称"
          />
          <Select value={strategyType} onChange={setStrategyType} style={{ width: 150 }} options={Object.entries(TEMPLATE_MAP).map(([k, v]) => ({ value: k, label: v }))} />
        </Space>
        <Space>
          <Tooltip title="语法检查">
            <Button icon={<CheckCircleOutlined />} loading={validating} onClick={handleValidate}>验证</Button>
          </Tooltip>
          <Tooltip title="沙箱运行">
            <Button icon={<PlayCircleOutlined />} loading={running} onClick={handleSandboxRun} type="primary">运行</Button>
          </Tooltip>
          <Tooltip title="保存">
            <Button icon={<SaveOutlined />} loading={saving} onClick={() => handleSave(false)}>保存</Button>
          </Tooltip>
          <Tooltip title="版本历史">
            <Button icon={<HistoryOutlined />} onClick={() => { if (currentId) setVersionDrawerOpen(true); else message.info('请先保存策略'); }}>版本</Button>
          </Tooltip>
          <Tooltip title="新建策略">
            <Button icon={<PlusOutlined />} onClick={() => setNewStrategyModalOpen(true)}>新建</Button>
          </Tooltip>
        </Space>
      </div>

      {/* Main content: sidebar + editor + output */}
      <div style={{ flex: 1, display: 'flex', gap: 12, minHeight: 0 }}>
        {/* Strategy file tree */}
        <Card
          style={{ width: 220, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', flexShrink: 0, overflow: 'auto' }}
          styles={{ body: { padding: '8px 0' } }}
        >
          <div style={{ padding: '4px 12px', color: '#8c8c8c', fontSize: 12, marginBottom: 4 }}>
            <FolderOutlined /> 策略列表
          </div>
          {loading && <div style={{ textAlign: 'center', padding: 12 }}><Spin size="small" /></div>}
          {strategies.length === 0 && !loading && (
            <Empty description="暂无策略" image={Empty.PRESENTED_IMAGE_SIMPLE} style={{ padding: '20px 0' }} />
          )}
          {strategies.map((s) => (
            <div
              key={s.id}
              style={{
                padding: '6px 12px',
                cursor: 'pointer',
                background: currentId === s.id ? 'rgba(22,119,255,0.15)' : 'transparent',
                borderLeft: currentId === s.id ? '2px solid #1677ff' : '2px solid transparent',
              }}
              onClick={() => loadStrategy(s.id)}
            >
              <div style={{ overflow: 'hidden' }}>
                <div style={{ color: currentId === s.id ? '#1677ff' : '#e0e0e0', fontSize: 13, whiteSpace: 'nowrap', textOverflow: 'ellipsis', overflow: 'hidden' }}>{s.name}</div>
                <div style={{ color: '#8c8c8c', fontSize: 11 }}>
                  <Tag color="blue" style={{ fontSize: 10, lineHeight: '16px', padding: '0 4px' }}>{TEMPLATE_MAP[s.type as StrategyType] || s.type}</Tag>
                  v{s.version}
                </div>
              </div>
            </div>
          ))}
        </Card>

        {/* Editor area */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
          <Card
            style={{ flex: 1, background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', overflow: 'hidden' }}
            styles={{ body: { padding: 0, height: '100%' } }}
          >
            <div style={{ height: '100%' }}>
              <MonacoEditor
                height="100%"
                language="python"
                theme="vs-dark"
                value={code}
                onChange={handleCodeChange}
                onMount={() => setEditorReady(true)}
                options={{
                  minimap: { enabled: false },
                  fontSize: 14,
                  tabSize: 4,
                  scrollBeyondLastLine: false,
                  wordWrap: 'on',
                  automaticLayout: true,
                  suggestOnTriggerCharacters: true,
                  quickSuggestions: true,
                  folding: true,
                  lineNumbers: 'on',
                  renderWhitespace: 'selection',
                }}
              />
            </div>
          </Card>
        </div>

        {/* Right panel: config + output */}
        <div style={{ width: 340, display: 'flex', flexDirection: 'column', gap: 12, flexShrink: 0 }}>
          <Card
            style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)' }}
            styles={{ body: { padding: 12 } }}
            title={<span style={{ color: '#e0e0e0', fontSize: 13 }}><SettingOutlined /> 参数配置</span>}
          >
            <TextArea
              value={paramsJson}
              onChange={e => setParamsJson(e.target.value)}
              rows={6}
              style={{ background: '#0f1923', color: '#e0e0e0', borderColor: 'rgba(255,255,255,0.15)', fontFamily: 'monospace', fontSize: 12 }}
              placeholder='{"period": 20}'
            />
          </Card>

          {/* Validation result */}
          {validationResult && (
            <Card
              style={{ background: '#0d1b2a', borderColor: validationResult.valid ? 'rgba(82,196,26,0.3)' : 'rgba(255,77,79,0.3)' }}
              styles={{ body: { padding: 12 } }}
              title={<span style={{ color: validationResult.valid ? '#52c41a' : '#ff4d4f', fontSize: 13 }}><CheckCircleOutlined /> 验证结果</span>}
            >
              {validationResult.errors.map((e, i) => (
                <div key={i} style={{ color: '#ff4d4f', fontSize: 12, marginBottom: 4 }}>✗ {e}</div>
              ))}
              {validationResult.warnings.map((w, i) => (
                <div key={i} style={{ color: '#faad14', fontSize: 12, marginBottom: 4 }}>⚠ {w}</div>
              ))}
              {validationResult.valid && validationResult.errors.length === 0 && validationResult.warnings.length === 0 && (
                <div style={{ color: '#52c41a', fontSize: 12 }}>✓ 代码验证通过，无错误或警告</div>
              )}
            </Card>
          )}

          {/* Sandbox output */}
          {sandboxResult && (
            <Card
              style={{ background: '#0d1b2a', borderColor: 'rgba(255,255,255,0.06)', flex: 1, overflow: 'auto' }}
              styles={{ body: { padding: 12 } }}
              title={<span style={{ color: '#e0e0e0', fontSize: 13 }}><PlayCircleOutlined /> 运行结果 ({sandboxResult.execution_time_ms.toFixed(0)}ms)</span>}
            >
              {sandboxResult.errors.length > 0 && (
                <div style={{ marginBottom: 8 }}>
                  <div style={{ color: '#ff4d4f', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>错误:</div>
                  {sandboxResult.errors.map((e, i) => (
                    <div key={i} style={{ color: '#ff4d4f', fontSize: 12, marginBottom: 2 }}>{e}</div>
                  ))}
                </div>
              )}
              {sandboxResult.signals.length > 0 && (
                <div style={{ marginBottom: 8 }}>
                  <div style={{ color: '#52c41a', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>信号 ({sandboxResult.signals.length}):</div>
                  {sandboxResult.signals.map((s, i) => (
                    <div key={i} style={{ color: '#e0e0e0', fontSize: 12, marginBottom: 2 }}>
                      {String(s.side).toUpperCase()} {String(s.amount)} {String(s.symbol)}
                    </div>
                  ))}
                </div>
              )}
              {sandboxResult.logs.length > 0 && (
                <div>
                  <div style={{ color: '#8c8c8c', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>日志:</div>
                  <div style={{ maxHeight: 200, overflow: 'auto' }}>
                    {sandboxResult.logs.map((l, i) => (
                      <div key={i} style={{ color: '#8c8c8c', fontSize: 11, fontFamily: 'monospace', marginBottom: 1 }}>{l}</div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>

      {/* Version history drawer */}
      <Drawer
        title={<span style={{ color: '#e0e0e0' }}>版本历史</span>}
        open={versionDrawerOpen}
        onClose={() => setVersionDrawerOpen(false)}
        styles={{ body: { background: '#0d1b2a' }, header: { background: '#0d1b2a', borderBottom: '1px solid rgba(255,255,255,0.08)' } }}
      >
        <div>
          {versions.length === 0 && <div style={{ color: '#8c8c8c', textAlign: 'center', padding: 20 }}>暂无版本</div>}
          {versions.map((v) => (
            <div
              key={v.id}
              style={{ padding: '8px 0', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}
            >
              <div>
                <div style={{ color: '#e0e0e0' }}>v{v.version}</div>
                <div style={{ color: '#8c8c8c', fontSize: 12 }}>{v.change_note || '无说明'}</div>
                <div style={{ color: '#666', fontSize: 11 }}>{v.created_at ? new Date(v.created_at).toLocaleString('zh-CN') : ''}</div>
              </div>
              <Button size="small" type="link" onClick={() => loadVersion(v.id)}>加载</Button>
            </div>
          ))}
        </div>
      </Drawer>

      {/* New strategy modal */}
      <Modal
        title="新建策略"
        open={newStrategyModalOpen}
        onOk={() => {
          setCurrentId(null);
          setCode(DEFAULT_CODE);
          setName('New Strategy');
          setDescription('');
          setStrategyType('custom');
          setParamsJson('{}');
          setValidationResult(null);
          setSandboxResult(null);
          setNewStrategyModalOpen(false);
          message.info('新策略已准备好，编写代码后点击保存');
        }}
        onCancel={() => setNewStrategyModalOpen(false)}
        okText="创建"
      >
        <Form layout="vertical">
          <Form.Item label="从模板创建">
            <Select
              style={{ width: '100%' }}
              placeholder="选择模板（可选）"
              allowClear
              onChange={(val) => {
                if (val === 'custom') setCode(DEFAULT_CODE);
              }}
              options={Object.entries(TEMPLATE_MAP).map(([k, v]) => ({ value: k, label: v }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
