'use client';

import React, { useState, useRef, useEffect } from 'react';
import {
  Input,
  Button,
  Tabs,
  Card,
  Space,
  Tag,
  Typography,
  Spin,
  Empty,
  Tooltip,
} from 'antd';
import {
  SendOutlined,
  RobotOutlined,
  CodeOutlined,
  ThunderboltOutlined,
  LineChartOutlined,
  MessageOutlined,
  CopyOutlined,
  BulbOutlined,
} from '@ant-design/icons';
import { useTheme } from '@/components/ThemeProvider';
import { PageWrapper } from '@/components/PageWrapper';

const { TextArea } = Input;
const { Text, Title, Paragraph } = Typography;

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
}

const PRESET_PROMPTS = [
  { label: '生成RSI策略', icon: <CodeOutlined />, prompt: '请生成一个RSI超买超卖反转策略，当RSI低于30买入，高于70卖出，带有ATR止损' },
  { label: '优化网格策略', icon: <BulbOutlined />, prompt: '如何优化网格策略，在趋势行情中减少亏损？' },
  { label: '行情分析', icon: <LineChartOutlined />, prompt: '分析当前加密货币市场的主要趋势和风险' },
  { label: '均线交叉', icon: <ThunderboltOutlined />, prompt: '生成一个双均线交叉策略，快线10慢线30，配合成交量确认' },
];

export default function AIAssistantPage() {
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';
  const [activeTab, setActiveTab] = useState('chat');
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [strategyDesc, setStrategyDesc] = useState('');
  const [strategyResult, setStrategyResult] = useState('');
  const [strategyLoading, setStrategyLoading] = useState(false);
  const [optimizeCode, setOptimizeCode] = useState('');
  const [optimizeResult, setOptimizeResult] = useState('');
  const [optimizeLoading, setOptimizeLoading] = useState(false);
  const [analysisResult, setAnalysisResult] = useState('');
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  const bgColor = isDark ? '#0f1923' : '#f0f2f5';
  const cardBg = isDark ? '#0d1b2a' : '#fff';
  const textColor = isDark ? '#e0e0e0' : '#333';
  const subTextColor = isDark ? '#8c8c8c' : '#666';
  const borderColor = isDark ? 'rgba(255,255,255,0.06)' : '#f0f0f0';
  const inputBg = isDark ? '#0a1628' : '#fafafa';
  const assistantBg = isDark ? '#0a1628' : '#e6f4ff';
  const userBg = isDark ? '#0d2137' : '#e8f5e9';

  // 流式SSE请求
  const streamRequest = async (endpoint: string, body: Record<string, unknown>, onChunk: (text: string) => void) => {
    const resp = await fetch(`/api/ai/${endpoint}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const reader = resp.body?.getReader();
    if (!reader) throw new Error('No reader');
    const decoder = new TextDecoder();
    let buffer = '';
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.done) return;
            if (data.error) throw new Error(data.error);
            if (data.content) onChunk(data.content);
          } catch {
            // skip
          }
        }
      }
    }
  };

  const handleChatSend = async () => {
    if (!chatInput.trim() || chatLoading) return;
    const msg = chatInput.trim();
    setChatInput('');
    setChatMessages((prev) => [...prev, { role: 'user', content: msg, timestamp: Date.now() }]);
    setChatLoading(true);
    let assistantMsg = '';
    setChatMessages((prev) => [...prev, { role: 'assistant', content: '', timestamp: Date.now() }]);
    try {
      const history = chatMessages.map((m) => ({ role: m.role, content: m.content }));
      await streamRequest('chat/stream', { message: msg, history }, (chunk) => {
        assistantMsg += chunk;
        setChatMessages((prev) => {
          const copy = [...prev];
          copy[copy.length - 1] = { role: 'assistant', content: assistantMsg, timestamp: Date.now() };
          return copy;
        });
      });
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : '对话失败';
      setChatMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = { role: 'assistant', content: `错误: ${errorMsg}`, timestamp: Date.now() };
        return copy;
      });
    } finally {
      setChatLoading(false);
    }
  };

  const handleGenerateStrategy = async () => {
    if (!strategyDesc.trim() || strategyLoading) return;
    setStrategyLoading(true);
    setStrategyResult('');
    let result = '';
    try {
      await streamRequest('generate-strategy/stream', { description: strategyDesc }, (chunk) => {
        result += chunk;
        setStrategyResult(result);
      });
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : '生成失败';
      setStrategyResult(`错误: ${errorMsg}`);
    } finally {
      setStrategyLoading(false);
    }
  };

  const handleOptimizeStrategy = async () => {
    if (!optimizeCode.trim() || optimizeLoading) return;
    setOptimizeLoading(true);
    setOptimizeResult('');
    let result = '';
    try {
      await streamRequest('optimize-strategy/stream', { code: optimizeCode }, (chunk) => {
        result += chunk;
        setOptimizeResult(result);
      });
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : '优化失败';
      setOptimizeResult(`错误: ${errorMsg}`);
    } finally {
      setOptimizeLoading(false);
    }
  };

  const handleMarketAnalysis = async () => {
    if (analysisLoading) return;
    setAnalysisLoading(true);
    setAnalysisResult('');
    let result = '';
    try {
      const resp = await fetch('/api/ai/analyze-market', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const data = await resp.json();
      result = data.data?.analysis || data.error || '分析失败';
      setAnalysisResult(result);
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : '分析失败';
      setAnalysisResult(`错误: ${errorMsg}`);
    } finally {
      setAnalysisLoading(false);
    }
  };

  const renderMarkdown = (text: string) => {
    // Simple markdown rendering for code blocks and headers
    const lines = text.split('\n');
    const elements: React.ReactNode[] = [];
    let inCodeBlock = false;
    let codeContent = '';
    let codeLang = '';
    let key = 0;

    for (const line of lines) {
      if (line.startsWith('```')) {
        if (inCodeBlock) {
          elements.push(
            <pre
              key={key++}
              style={{
                background: isDark ? '#060d18' : '#f5f5f5',
                padding: 16,
                borderRadius: 8,
                overflow: 'auto',
                fontSize: 13,
                lineHeight: 1.6,
                border: `1px solid ${borderColor}`,
                position: 'relative',
              }}
            >
              <div style={{ position: 'absolute', top: 8, right: 8 }}>
                <Tooltip title="复制代码">
                  <Button
                    size="small"
                    type="text"
                    icon={<CopyOutlined />}
                    onClick={() => navigator.clipboard?.writeText(codeContent)}
                    style={{ color: subTextColor }}
                  />
                </Tooltip>
              </div>
              <code>{codeContent}</code>
            </pre>
          );
          codeContent = '';
          inCodeBlock = false;
        } else {
          inCodeBlock = true;
          codeLang = line.slice(3).trim();
        }
        continue;
      }
      if (inCodeBlock) {
        codeContent += (codeContent ? '\n' : '') + line;
        continue;
      }
      if (line.startsWith('# ')) {
        elements.push(<Title key={key++} level={3} style={{ color: textColor, marginTop: 16 }}>{line.slice(2)}</Title>);
      } else if (line.startsWith('## ')) {
        elements.push(<Title key={key++} level={4} style={{ color: textColor, marginTop: 12 }}>{line.slice(3)}</Title>);
      } else if (line.startsWith('### ')) {
        elements.push(<Title key={key++} level={5} style={{ color: textColor, marginTop: 8 }}>{line.slice(4)}</Title>);
      } else if (line.startsWith('- ')) {
        elements.push(<div key={key++} style={{ paddingLeft: 16, color: textColor, lineHeight: 1.8 }}>&#8226; {line.slice(2)}</div>);
      } else if (line.startsWith('| ')) {
        elements.push(<div key={key++} style={{ fontFamily: 'monospace', fontSize: 13, color: textColor, lineHeight: 1.8 }}>{line}</div>);
      } else if (line.trim()) {
        elements.push(<div key={key++} style={{ color: textColor, lineHeight: 1.8 }}>{line}</div>);
      } else {
        elements.push(<div key={key++} style={{ height: 8 }} />);
      }
    }
    return elements;
  };

  const tabItems = [
    {
      key: 'chat',
      label: (
        <span><MessageOutlined /> AI对话</span>
      ),
      children: (
        <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 200px)', minHeight: 500 }}>
          {/* Quick prompts */}
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            {PRESET_PROMPTS.map((p) => (
              <Tag
                key={p.label}
                style={{
                  cursor: 'pointer',
                  background: isDark ? '#0d2137' : '#e6f4ff',
                  borderColor: isDark ? '#1a3a5c' : '#91caff',
                  color: textColor,
                  padding: '4px 12px',
                  borderRadius: 16,
                }}
                onClick={() => { setChatInput(p.prompt); }}
              >
                {p.icon} {p.label}
              </Tag>
            ))}
          </div>

          {/* Chat area */}
          <div
            style={{
              flex: 1,
              overflow: 'auto',
              padding: 16,
              background: isDark ? '#060d18' : '#fafafa',
              borderRadius: 8,
              border: `1px solid ${borderColor}`,
              marginBottom: 12,
            }}
          >
            {chatMessages.length === 0 && (
              <div style={{ textAlign: 'center', paddingTop: 80 }}>
                <RobotOutlined style={{ fontSize: 48, color: subTextColor, marginBottom: 16 }} />
                <div style={{ color: subTextColor, fontSize: 16, marginBottom: 8 }}>你好，我是玄鲸AI助手</div>
                <div style={{ color: subTextColor, fontSize: 13 }}>可以帮你生成策略、优化代码、分析行情，或回答量化交易问题</div>
              </div>
            )}
            {chatMessages.map((msg, idx) => (
              <div
                key={idx}
                style={{
                  display: 'flex',
                  justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start',
                  marginBottom: 12,
                }}
              >
                <div
                  style={{
                    maxWidth: '75%',
                    padding: '10px 16px',
                    borderRadius: 12,
                    background: msg.role === 'user' ? userBg : assistantBg,
                    color: textColor,
                    fontSize: 14,
                    lineHeight: 1.7,
                    border: `1px solid ${borderColor}`,
                    whiteSpace: 'pre-wrap',
                    wordBreak: 'break-word',
                  }}
                >
                  {msg.role === 'assistant' && msg.content === '' && chatLoading ? (
                    <Spin size="small" />
                  ) : (
                    msg.role === 'assistant' ? renderMarkdown(msg.content) : msg.content
                  )}
                </div>
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>

          {/* Input area */}
          <div style={{ display: 'flex', gap: 8 }}>
            <TextArea
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onPressEnter={(e) => {
                if (!e.shiftKey) { e.preventDefault(); handleChatSend(); }
              }}
              placeholder="输入问题或描述策略思路... (Enter发送, Shift+Enter换行)"
              autoSize={{ minRows: 1, maxRows: 4 }}
              style={{ background: inputBg, color: textColor }}
              disabled={chatLoading}
            />
            <Button
              type="primary"
              icon={<SendOutlined />}
              onClick={handleChatSend}
              loading={chatLoading}
              style={{ height: 40, width: 40 }}
            />
          </div>
        </div>
      ),
    },
    {
      key: 'generate',
      label: (
        <span><CodeOutlined /> 生成策略</span>
      ),
      children: (
        <div style={{ display: 'flex', gap: 16, minHeight: 'calc(100vh - 240px)' }}>
          <div style={{ flex: 1 }}>
            <Card
              title="描述你的交易思路"
              styles={{ header: { background: cardBg, color: textColor, borderBottomColor: borderColor }, body: { background: cardBg } }}
              style={{ borderColor }}
            >
              <TextArea
                value={strategyDesc}
                onChange={(e) => setStrategyDesc(e.target.value)}
                placeholder="例如：当RSI低于30且价格在布林带下轨附近时买入，RSI高于70且在上轨附近时卖出，止损1.5倍ATR，止盈2倍ATR"
                autoSize={{ minRows: 6, maxRows: 12 }}
                style={{ background: inputBg, color: textColor, marginBottom: 12 }}
              />
              <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
                {PRESET_PROMPTS.filter((_, i) => i % 2 === 0).map((p) => (
                  <Tag
                    key={p.label}
                    style={{ cursor: 'pointer', background: isDark ? '#0d2137' : '#e6f4ff', borderColor: isDark ? '#1a3a5c' : '#91caff', color: textColor, padding: '4px 12px', borderRadius: 16 }}
                    onClick={() => setStrategyDesc(p.prompt)}
                  >
                    {p.icon} {p.label}
                  </Tag>
                ))}
              </div>
              <Button
                type="primary"
                icon={<RobotOutlined />}
                onClick={handleGenerateStrategy}
                loading={strategyLoading}
                disabled={!strategyDesc.trim()}
              >
                AI生成策略代码
              </Button>
            </Card>
          </div>
          <div style={{ flex: 1 }}>
            <Card
              title="生成结果"
              styles={{ header: { background: cardBg, color: textColor, borderBottomColor: borderColor }, body: { background: isDark ? '#060d18' : '#fafafa', maxHeight: 'calc(100vh - 320px)', overflow: 'auto' } }}
              style={{ borderColor }}
              extra={
                strategyResult ? (
                  <Button size="small" icon={<CopyOutlined />} onClick={() => navigator.clipboard?.writeText(strategyResult)}>复制</Button>
                ) : null
              }
            >
              {strategyLoading && !strategyResult ? (
                <div style={{ textAlign: 'center', padding: 40 }}>
                  <Spin tip="AI正在生成策略代码..." />
                </div>
              ) : strategyResult ? (
                <div style={{ fontSize: 13, lineHeight: 1.8 }}>{renderMarkdown(strategyResult)}</div>
              ) : (
                <Empty description="在左侧描述交易思路，AI将生成策略代码" image={Empty.PRESENTED_IMAGE_SIMPLE} />
              )}
            </Card>
          </div>
        </div>
      ),
    },
    {
      key: 'optimize',
      label: (
        <span><BulbOutlined /> 策略优化</span>
      ),
      children: (
        <div style={{ display: 'flex', gap: 16, minHeight: 'calc(100vh - 240px)' }}>
          <div style={{ flex: 1 }}>
            <Card
              title="粘贴策略代码"
              styles={{ header: { background: cardBg, color: textColor, borderBottomColor: borderColor }, body: { background: cardBg } }}
              style={{ borderColor }}
            >
              <TextArea
                value={optimizeCode}
                onChange={(e) => setOptimizeCode(e.target.value)}
                placeholder="粘贴你的策略Python代码，AI将分析弱点并给出优化建议..."
                autoSize={{ minRows: 10, maxRows: 20 }}
                style={{ background: isDark ? '#060d18' : '#f5f5f5', color: textColor, fontFamily: 'monospace', fontSize: 13 }}
              />
              <Button
                type="primary"
                icon={<BulbOutlined />}
                onClick={handleOptimizeStrategy}
                loading={optimizeLoading}
                disabled={!optimizeCode.trim()}
                style={{ marginTop: 12 }}
              >
                AI优化分析
              </Button>
            </Card>
          </div>
          <div style={{ flex: 1 }}>
            <Card
              title="优化建议"
              styles={{ header: { background: cardBg, color: textColor, borderBottomColor: borderColor }, body: { background: isDark ? '#060d18' : '#fafafa', maxHeight: 'calc(100vh - 320px)', overflow: 'auto' } }}
              style={{ borderColor }}
            >
              {optimizeLoading && !optimizeResult ? (
                <div style={{ textAlign: 'center', padding: 40 }}>
                  <Spin tip="AI正在分析策略..." />
                </div>
              ) : optimizeResult ? (
                <div style={{ fontSize: 13, lineHeight: 1.8 }}>{renderMarkdown(optimizeResult)}</div>
              ) : (
                <Empty description="粘贴策略代码后点击分析" image={Empty.PRESENTED_IMAGE_SIMPLE} />
              )}
            </Card>
          </div>
        </div>
      ),
    },
    {
      key: 'analysis',
      label: (
        <span><LineChartOutlined /> 行情分析</span>
      ),
      children: (
        <Card
          title="AI行情分析"
          styles={{ header: { background: cardBg, color: textColor, borderBottomColor: borderColor }, body: { background: isDark ? '#060d18' : '#fafafa', minHeight: 400 } }}
          style={{ borderColor }}
          extra={
            <Button type="primary" icon={<LineChartOutlined />} onClick={handleMarketAnalysis} loading={analysisLoading}>
              开始分析
            </Button>
          }
        >
          {analysisLoading && !analysisResult ? (
            <div style={{ textAlign: 'center', padding: 60 }}>
              <Spin tip="AI正在分析市场行情..." />
            </div>
          ) : analysisResult ? (
            <div style={{ fontSize: 14, lineHeight: 1.8, padding: 16 }}>{renderMarkdown(analysisResult)}</div>
          ) : (
            <div style={{ textAlign: 'center', padding: 60 }}>
              <LineChartOutlined style={{ fontSize: 48, color: subTextColor, marginBottom: 16 }} />
              <div style={{ color: subTextColor, fontSize: 16, marginBottom: 8 }}>AI行情智能分析</div>
              <div style={{ color: subTextColor, fontSize: 13 }}>点击「开始分析」，AI将提供市场走势、交易机会和风险预警</div>
            </div>
          )}
        </Card>
      ),
    },
  ];

  return (
    <PageWrapper>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <Title level={4} style={{ color: textColor, margin: 0 }}>
            <RobotOutlined style={{ marginRight: 8 }} /> AI智能助手
          </Title>
          <Text style={{ color: subTextColor, fontSize: 13 }}>
            自然语言生成策略 / 智能优化 / 行情分析 / 对话助手
          </Text>
        </div>
        <Tag color="blue" style={{ borderRadius: 16, padding: '2px 12px' }}>
          <RobotOutlined /> AI驱动
        </Tag>
      </div>
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={tabItems}
        style={{ color: textColor }}
      />
    </PageWrapper>
  );
}
