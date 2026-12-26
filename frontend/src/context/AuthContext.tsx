import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, getToken, setToken } from '../lib/api';

export interface AuthUser {
  id: number;
  user_code: string;
  full_name: string;
  email: string;
  role: 'STUDENT' | 'LECTURER' | 'LIBRARIAN' | 'INVENTORY' | 'ACCOUNTANT' | 'ADMIN';
  branch_code: string | null;
  preferred_language: string;
  is_active: boolean;
}

interface RegisterPayload {
  user_code: string;
  full_name: string;
  email: string;
  password: string;
  role: 'STUDENT' | 'LECTURER';
  phone?: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  theme: 'light' | 'dark';
  unreadCount: number;
  toggleTheme: () => void;
  login: (userCode: string, password: string) => Promise<AuthUser>;
  register: (payload: RegisterPayload) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshNotificationsCount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [unreadCount, setUnreadCount] = useState(0);
  const [theme, setTheme] = useState<'light' | 'dark'>(
    () => (localStorage.getItem('lib_theme') === 'dark' ? 'dark' : 'light')
  );

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('lib_theme', theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'light' ? 'dark' : 'light'));
  }, []);

  const refreshNotificationsCount = useCallback(async () => {
    if (!getToken()) return;
    try {
      const data = await apiRequest<{ unread_count: number }>('/api/v1/notifications');
      setUnreadCount(data.unread_count || 0);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    const boot = async () => {
      if (!getToken()) {
        setLoading(false);
        return;
      }
      try {
        const me = await apiRequest<AuthUser>('/api/v1/auth/me');
        setUser(me);
        refreshNotificationsCount();
      } catch {
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    boot();
  }, [refreshNotificationsCount]);

  const login = async (userCode: string, password: string) => {
    const data = await apiRequest<{ access_token: string; user: AuthUser }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ user_code: userCode, password }),
    });
    setToken(data.access_token);
    setUser(data.user);
    refreshNotificationsCount();
    return data.user;
  };

  const register = async (payload: RegisterPayload) => {
    const data = await apiRequest<{ access_token: string; user: AuthUser }>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setToken(data.access_token);
    setUser(data.user);
    refreshNotificationsCount();
    return data.user;
  };

  const logout = async () => {
    try {
      await apiRequest('/api/v1/auth/logout', { method: 'POST' });
    } catch {
      /* ignore */
    }
    setToken(null);
    setUser(null);
    setUnreadCount(0);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, theme, unreadCount, toggleTheme, login, register, logout, refreshNotificationsCount }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
