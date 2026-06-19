"use client";

import React, { createContext, useContext, useState, useCallback } from "react";
import { notification } from "antd";
import type { NotificationInstance } from "antd/es/notification/interface";

interface NotificationMessage {
  id: string;
  type: "success" | "error" | "warning" | "info";
  title: string;
  message: string;
  timestamp: number;
}

interface NotificationContextType {
  notifications: NotificationMessage[];
  addNotification: (type: NotificationMessage["type"], title: string, message: string) => void;
  clearNotifications: () => void;
}

const NotificationContext = createContext<NotificationContextType | null>(null);

export function useNotifications(): NotificationContextType {
  const ctx = useContext(NotificationContext);
  if (!ctx) throw new Error("useNotifications must be used within NotificationProvider");
  return ctx;
}

export function NotificationProvider({ children }: { children: React.ReactNode }) {
  const [notifications, setNotifications] = useState<NotificationMessage[]>([]);
  const [api, contextHolder] = notification.useNotification();

  const addNotification = useCallback(
    (type: NotificationMessage["type"], title: string, message: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const entry: NotificationMessage = {
        id,
        type,
        title,
        message,
        timestamp: Date.now(),
      };
      setNotifications((prev) => [entry, ...prev].slice(0, 50));

      // Show Ant Design notification
      const method = api[type] as NotificationInstance["success"];
      method({ message: title, description: message, placement: "topRight", duration: 5 });
    },
    [api]
  );

  const clearNotifications = useCallback(() => setNotifications([]), []);

  return (
    <NotificationContext.Provider value={{ notifications, addNotification, clearNotifications }}>
      {contextHolder}
      {children}
    </NotificationContext.Provider>
  );
}
