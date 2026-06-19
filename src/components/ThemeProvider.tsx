'use client';

import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';

export type ThemeMode = 'dark' | 'light';
export type UpDownColor = 'red_up' | 'green_up'; // red_up = 红涨绿跌, green_up = 绿涨红跌

export interface Preferences {
  themeMode: ThemeMode;
  upDownColor: UpDownColor;
  refreshInterval: number; // seconds, 5/10/30/60
  watchlist: string[];
  alertsEnabled: boolean;
}

const DEFAULT_PREFERENCES: Preferences = {
  themeMode: 'dark',
  upDownColor: 'red_up',
  refreshInterval: 10,
  watchlist: ['BTC/USDT', 'ETH/USDT', 'SOL/USDT'],
  alertsEnabled: true,
};

interface ThemeContextType {
  preferences: Preferences;
  setThemeMode: (mode: ThemeMode) => void;
  setUpDownColor: (colors: UpDownColor) => void;
  setRefreshInterval: (seconds: number) => void;
  setWatchlist: (symbols: string[]) => void;
  setAlertsEnabled: (enabled: boolean) => void;
  resetPreferences: () => void;
  // Derived color getters
  upColor: string;
  downColor: string;
  upBg: string;
  downBg: string;
}

const ThemeContext = createContext<ThemeContextType | null>(null);

const STORAGE_KEY = 'xuanjing_preferences';

function loadPreferences(): Preferences {
  if (typeof window === 'undefined') return DEFAULT_PREFERENCES;
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      return { ...DEFAULT_PREFERENCES, ...JSON.parse(stored) };
    }
  } catch {
    // ignore parse errors
  }
  return DEFAULT_PREFERENCES;
}

function savePreferences(prefs: Preferences): void {
  if (typeof window === 'undefined') return;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // ignore storage errors
  }
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [preferences, setPreferences] = useState<Preferences>(DEFAULT_PREFERENCES);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setPreferences(loadPreferences());
    setMounted(true);
  }, []);

  useEffect(() => {
    if (mounted) {
      savePreferences(preferences);
      // Apply theme to document body
      document.documentElement.setAttribute('data-theme', preferences.themeMode);
    }
  }, [preferences, mounted]);

  const updatePref = useCallback(<K extends keyof Preferences>(key: K, value: Preferences[K]) => {
    setPreferences((prev) => ({ ...prev, [key]: value }));
  }, []);

  const setThemeMode = useCallback((mode: ThemeMode) => updatePref('themeMode', mode), [updatePref]);
  const setUpDownColor = useCallback((colors: UpDownColor) => updatePref('upDownColor', colors), [updatePref]);
  const setRefreshInterval = useCallback((seconds: number) => updatePref('refreshInterval', seconds), [updatePref]);
  const setWatchlist = useCallback((symbols: string[]) => updatePref('watchlist', symbols), [updatePref]);
  const setAlertsEnabled = useCallback((enabled: boolean) => updatePref('alertsEnabled', enabled), [updatePref]);
  const resetPreferences = useCallback(() => setPreferences(DEFAULT_PREFERENCES), []);

  const isRedUp = preferences.upDownColor === 'red_up';

  const value: ThemeContextType = {
    preferences,
    setThemeMode,
    setUpDownColor,
    setRefreshInterval,
    setWatchlist,
    setAlertsEnabled,
    resetPreferences,
    upColor: isRedUp ? '#ff4d4f' : '#52c41a',
    downColor: isRedUp ? '#52c41a' : '#ff4d4f',
    upBg: isRedUp ? 'rgba(255,77,79,0.1)' : 'rgba(82,196,26,0.1)',
    downBg: isRedUp ? 'rgba(82,196,26,0.1)' : 'rgba(255,77,79,0.1)',
  };

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextType {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return ctx;
}

// Hook that returns up/down colors only (doesn't require full provider)
export function useUpDownColors() {
  try {
    const { upColor, downColor, upBg, downBg, preferences } = useTheme();
    return { upColor, downColor, upBg, downBg, upDownColor: preferences.upDownColor };
  } catch {
    // Fallback when not in ThemeProvider
    return {
      upColor: '#ff4d4f',
      downColor: '#52c41a',
      upBg: 'rgba(255,77,79,0.1)',
      downBg: 'rgba(82,196,26,0.1)',
      upDownColor: 'red_up' as UpDownColor,
    };
  }
}
