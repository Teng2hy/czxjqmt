"use client";

import React from "react";
import { Spin, Result, Button } from "antd";

interface PageWrapperProps {
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  children: React.ReactNode;
}

export function PageWrapper({ loading, error, onRetry, children }: PageWrapperProps) {
  if (loading) {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: 300 }}>
        <Spin size="large" description="加载中..." />
      </div>
    );
  }

  if (error) {
    return (
      <Result
        status="error"
        title="加载失败"
        subTitle={error}
        extra={onRetry ? <Button onClick={onRetry}>重试</Button> : undefined}
      />
    );
  }

  return <>{children}</>;
}
