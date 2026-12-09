import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';
import { Platform } from 'react-native';

// Android emulator reaches host localhost via 10.0.2.2
const DEFAULT_HOST = Platform.OS === 'android' ? 'http://10.0.2.2:8000' : 'http://localhost:8000';

export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL ||
  (Constants.expoConfig?.extra?.apiBaseUrl as string | undefined) ||
  DEFAULT_HOST;

export const WS_BASE_URL =
  process.env.EXPO_PUBLIC_WS_URL ||
  API_BASE_URL.replace(/^http/, 'ws') + '/ws/live';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = await AsyncStorage.getItem('sub_mobile_token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  if (resp.status === 204) return undefined as T;
  return resp.json() as Promise<T>;
}

export const mobileApi = {
  login: (email: string, password: string) =>
    request<{ access_token: string; refresh_token: string; user: any }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (name: string, email: string, password: string, phone?: string) =>
    request<{ access_token: string; refresh_token: string; user: any }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password, phone }),
    }),
  me: () => request<any>('/api/auth/me'),
  getBuses: (params?: { route_code?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.route_code) qs.set('route_code', params.route_code);
    if (params?.search) qs.set('search', params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<any[]>(`/api/buses${suffix}`);
  },
  getBusEta: (busCode: string) => request<any>(`/api/buses/${busCode}/eta`),
  getRoutes: (search?: string) =>
    request<any[]>(`/api/routes${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getStops: (search?: string) =>
    request<any[]>(`/api/stops${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getNearbyStops: (lat: number, lon: number) =>
    request<any[]>(`/api/stops/nearby?lat=${lat}&lon=${lon}&radius_m=3000`),
  getStopDetail: (stopId: string) => request<any>(`/api/stops/${stopId}`),
  getNotifications: () => request<any[]>('/api/notifications?limit=40'),
  getSubscriptions: () => request<any[]>('/api/notifications/subscriptions'),
  createSubscription: (payload: {
    route_id?: string | null;
    stop_id?: string | null;
    bus_id?: string | null;
    notification_preferences?: Record<string, boolean>;
  }) =>
    request<any>('/api/notifications/subscriptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteSubscription: (subId: string) =>
    request<void>(`/api/notifications/subscriptions/${subId}`, { method: 'DELETE' }),
  registerDeviceToken: (device_token: string, platform: 'android' | 'ios') =>
    request<any>('/api/notifications/device-token', {
      method: 'POST',
      body: JSON.stringify({ device_token, platform }),
    }),
};
