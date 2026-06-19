'use client';

import React, { useState, useEffect } from 'react';
import {
  Card,
  Input,
  Tag,
  Typography,
  Breadcrumb,
  Space,
  Spin,
  Empty,
  Button,
} from 'antd';
import {
  BookOutlined,
  SearchOutlined,
  ArrowLeftOutlined,
  RocketOutlined,
  ExperimentOutlined,
  LineChartOutlined,
  ThunderboltOutlined,
  QuestionCircleOutlined,
  CodeOutlined,
  FileTextOutlined,
} from '@ant-design/icons';
import { useTheme } from '@/components/ThemeProvider';
import { PageWrapper } from '@/components/PageWrapper';

const { Text, Title, Paragraph } = Typography;

interface DocCategory {
  id: string;
  name: string;
  icon: string;
  order: number;
  article_count: number;
}

interface DocArticle {
  id: string;
  title: string;
  category: string;
  tags: string[];
  snippet?: string;
  category_name?: string;
  content?: string;
}

const iconMap: Record<string, React.ReactNode> = {
  RocketOutlined: <RocketOutlined />,
  ExperimentOutlined: <ExperimentOutlined />,
  LineChartOutlined: <LineChartOutlined />,
  ThunderboltOutlined: <ThunderboltOutlined />,
  QuestionCircleOutlined: <QuestionCircleOutlined />,
  CodeOutlined: <CodeOutlined />,
  FileTextOutlined: <FileTextOutlined />,
  BookOutlined: <BookOutlined />,
};

export default function DocsCenterPage() {
  const { preferences } = useTheme();
  const isDark = preferences.themeMode === 'dark';
  const [categories, setCategories] = useState<DocCategory[]>([]);
  const [articles, setArticles] = useState<DocArticle[]>([]);
  const [searchResults, setSearchResults] = useState<DocArticle[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [currentArticle, setCurrentArticle] = useState<DocArticle | null>(null);
  const [currentCategory, setCurrentCategory] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [searchLoading, setSearchLoading] = useState(false);

  const cardBg = isDark ? '#0d1b2a' : '#fff';
  const textColor = isDark ? '#e0e0e0' : '#333';
  const subTextColor = isDark ? '#8c8c8c' : '#666';
  const borderColor = isDark ? 'rgba(255,255,255,0.06)' : '#f0f0f0';
  const inputBg = isDark ? '#0a1628' : '#fafafa';
  const activeBg = isDark ? '#0d2137' : '#e6f4ff';

  useEffect(() => {
    fetchCategories();
  }, []);

  const fetchCategories = async () => {
    try {
      const resp = await fetch('/api/docs/categories');
      const data = await resp.json();
      if (data.data) setCategories(data.data);
    } catch {
      // fallback
    }
  };

  const fetchArticles = async (categoryId: string) => {
    setLoading(true);
    setCurrentCategory(categoryId);
    setCurrentArticle(null);
    setSearchQuery('');
    setSearchResults([]);
    try {
      const resp = await fetch(`/api/docs/categories/${categoryId}/articles`);
      const data = await resp.json();
      if (data.data) setArticles(data.data);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const fetchArticle = async (articleId: string) => {
    setLoading(true);
    try {
      const resp = await fetch(`/api/docs/articles/${articleId}`);
      const data = await resp.json();
      if (data.data) setCurrentArticle(data.data);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearchLoading(true);
    setCurrentArticle(null);
    setCurrentCategory(null);
    try {
      const resp = await fetch(`/api/docs/search?q=${encodeURIComponent(searchQuery)}`);
      const data = await resp.json();
      if (data.data) setSearchResults(data.data);
    } catch {
      // ignore
    } finally {
      setSearchLoading(false);
    }
  };

  const renderMarkdown = (text: string) => {
    const lines = text.split('\n');
    const elements: React.ReactNode[] = [];
    let inCodeBlock = false;
    let codeContent = '';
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
              }}
            >
              <code>{codeContent}</code>
            </pre>
          );
          codeContent = '';
          inCodeBlock = false;
        } else {
          inCodeBlock = true;
        }
        continue;
      }
      if (inCodeBlock) {
        codeContent += (codeContent ? '\n' : '') + line;
        continue;
      }
      if (line.startsWith('# ')) {
        elements.push(<Title key={key++} level={2} style={{ color: textColor, marginTop: 24 }}>{line.slice(2)}</Title>);
      } else if (line.startsWith('## ')) {
        elements.push(<Title key={key++} level={3} style={{ color: textColor, marginTop: 20 }}>{line.slice(3)}</Title>);
      } else if (line.startsWith('### ')) {
        elements.push(<Title key={key++} level={4} style={{ color: textColor, marginTop: 16 }}>{line.slice(4)}</Title>);
      } else if (line.startsWith('- ')) {
        elements.push(<div key={key++} style={{ paddingLeft: 16, color: textColor, lineHeight: 2 }}>&#8226; {line.slice(2)}</div>);
      } else if (line.startsWith('| ')) {
        elements.push(<div key={key++} style={{ fontFamily: 'monospace', fontSize: 13, color: textColor, lineHeight: 2 }}>{line}</div>);
      } else if (line.trim()) {
        elements.push(<Paragraph key={key++} style={{ color: textColor, lineHeight: 1.8, marginBottom: 8 }}>{line}</Paragraph>);
      } else {
        elements.push(<div key={key++} style={{ height: 8 }} />);
      }
    }
    return elements;
  };

  // Article detail view
  if (currentArticle) {
    return (
      <PageWrapper>
        <div style={{ marginBottom: 16 }}>
          <Breadcrumb
            items={[
              { title: <a onClick={() => { setCurrentArticle(null); setCurrentCategory(null); setSearchResults([]); }} style={{ color: subTextColor }}>文档中心</a> },
              ...(currentArticle.category_name ? [{ title: <a onClick={() => { setCurrentArticle(null); fetchArticles(currentArticle.category); }} style={{ color: subTextColor }}>{currentArticle.category_name}</a> }] : []),
              { title: currentArticle.title },
            ]}
          />
        </div>
        <Card
          styles={{ header: { display: 'none' }, body: { background: cardBg, padding: '32px 40px' } }}
          style={{ borderColor, maxWidth: 900, margin: '0 auto' }}
        >
          <div style={{ marginBottom: 16 }}>
            {currentArticle.tags?.map((tag: string) => (
              <Tag key={tag} style={{ borderRadius: 12, background: activeBg, borderColor: isDark ? '#1a3a5c' : '#91caff', color: textColor }}>{tag}</Tag>
            ))}
          </div>
          <div>{renderMarkdown(currentArticle.content || '')}</div>
        </Card>
      </PageWrapper>
    );
  }

  // Search results view
  if (searchResults.length > 0 || (searchQuery && !searchLoading)) {
    return (
      <PageWrapper>
        <div style={{ marginBottom: 16, display: 'flex', alignItems: 'center', gap: 12 }}>
          <Button icon={<ArrowLeftOutlined />} type="text" onClick={() => { setSearchResults([]); setSearchQuery(''); }} style={{ color: subTextColor }}>
            返回
          </Button>
          <Text style={{ color: textColor, fontSize: 16 }}>搜索结果: &quot;{searchQuery}&quot;</Text>
        </div>
        <div style={{ background: cardBg, borderRadius: 6, border: `1px solid ${borderColor}`, overflow: 'hidden' }}>
          {searchLoading && <div style={{ textAlign: 'center', padding: 24 }}>加载中...</div>}
          {searchResults.map((item: DocArticle) => (
            <div
              key={item.id}
              onClick={() => fetchArticle(item.id)}
              style={{ cursor: 'pointer', padding: '12px 16px', borderBottom: `1px solid ${borderColor}` }}
            >
              <div style={{ color: textColor, fontWeight: 500, marginBottom: 4 }}>{item.title}</div>
              <div>
                <Tag style={{ borderRadius: 12, background: activeBg, borderColor: isDark ? '#1a3a5c' : '#91caff', color: textColor }}>{item.category_name}</Tag>
                <div style={{ color: subTextColor, fontSize: 13, marginTop: 4 }}>{item.snippet}</div>
              </div>
            </div>
          ))}
        </div>
        {searchResults.length === 0 && !searchLoading && (
          <Empty description={`未找到与"${searchQuery}"相关的文档`} style={{ marginTop: 40 }} />
        )}
      </PageWrapper>
    );
  }

  // Article list for a category
  if (currentCategory) {
    const cat = categories.find((c) => c.id === currentCategory);
    return (
      <PageWrapper>
        <div style={{ marginBottom: 16, display: 'flex', alignItems: 'center', gap: 12 }}>
          <Button icon={<ArrowLeftOutlined />} type="text" onClick={() => setCurrentCategory(null)} style={{ color: subTextColor }}>
            返回
          </Button>
          <Text style={{ color: textColor, fontSize: 16 }}>{cat?.name || '文章列表'}</Text>
        </div>
        <Card styles={{ header: { display: 'none' }, body: { background: cardBg } }} style={{ borderColor }}>
          {loading && <div style={{ textAlign: 'center', padding: 24 }}>加载中...</div>}
          {articles.map((item: DocArticle) => (
            <div
              key={item.id}
              onClick={() => fetchArticle(item.id)}
              style={{ cursor: 'pointer', padding: '16px', borderBottom: `1px solid ${borderColor}` }}
            >
              <div style={{ display: 'flex', gap: 8 }}>
                <FileTextOutlined style={{ fontSize: 20, color: '#1677ff', marginTop: 4, flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ color: textColor, fontSize: 15, fontWeight: 500 }}>{item.title}</div>
                  <div style={{ display: 'flex', gap: 6, marginTop: 4 }}>
                    {item.tags?.map((tag: string) => (
                      <Tag key={tag} style={{ borderRadius: 12, fontSize: 11 }}>{tag}</Tag>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </Card>
      </PageWrapper>
    );
  }

  // Main category grid
  return (
    <PageWrapper>
      <div style={{ marginBottom: 24 }}>
        <Title level={4} style={{ color: textColor, margin: 0 }}>
          <BookOutlined style={{ marginRight: 8 }} /> 文档中心
        </Title>
        <Text style={{ color: subTextColor, fontSize: 13 }}>系统使用指南、策略开发文档和常见问题</Text>
      </div>

      {/* Search bar */}
      <div style={{ marginBottom: 24 }}>
        <Input.Search
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onSearch={handleSearch}
          placeholder="搜索文档..."
          enterButton={<><SearchOutlined /> 搜索</>}
          size="large"
          style={{ maxWidth: 600 }}
        />
      </div>

      {/* Category cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 16 }}>
        {categories.map((cat) => (
          <Card
            key={cat.id}
            hoverable
            onClick={() => fetchArticles(cat.id)}
            styles={{ body: { background: cardBg, padding: 24 } }}
            style={{ borderColor, cursor: 'pointer' }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
              <div
                style={{
                  width: 48,
                  height: 48,
                  borderRadius: 12,
                  background: activeBg,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: 22,
                  color: '#1677ff',
                }}
              >
                {iconMap[cat.icon] || <BookOutlined />}
              </div>
              <div>
                <div style={{ color: textColor, fontSize: 16, fontWeight: 600, marginBottom: 4 }}>{cat.name}</div>
                <div style={{ color: subTextColor, fontSize: 13 }}>{cat.article_count} 篇文章</div>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </PageWrapper>
  );
}
