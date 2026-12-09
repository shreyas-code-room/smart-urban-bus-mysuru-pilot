import React, { createContext, useContext, useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { mobileApi } from '../services/api';

interface AppContextValue {
  user: any | null;
  guestMode: boolean;
  language: 'en' | 'kn';
  favouriteRoutes: any[];
  favouriteStops: any[];
  recentSearches: string[];
  notifPrefs: {
    traffic_delay: boolean;
    bus_approaching: boolean;
    route_diversion: boolean;
    recovery: boolean;
  };
  setGuestMode: (g: boolean) => void;
  setLanguage: (l: 'en' | 'kn') => void;
  signIn: (email: string, password: string) => Promise<void>;
  registerUser: (name: string, email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  toggleFavouriteRoute: (route: any) => Promise<void>;
  toggleFavouriteStop: (stop: any) => Promise<void>;
  addRecentSearch: (q: string) => Promise<void>;
  updateNotifPrefs: (prefs: AppContextValue['notifPrefs']) => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<any | null>(null);
  const [guestMode, setGuestMode] = useState(false);
  const [language, setLanguage] = useState<'en' | 'kn'>('en');
  const [favouriteRoutes, setFavouriteRoutes] = useState<any[]>([]);
  const [favouriteStops, setFavouriteStops] = useState<any[]>([]);
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const [notifPrefs, setNotifPrefs] = useState({
    traffic_delay: true,
    bus_approaching: true,
    route_diversion: true,
    recovery: true,
  });

  useEffect(() => {
    (async () => {
      const [token, fRoutes, fStops, recents, prefs] = await Promise.all([
        AsyncStorage.getItem('sub_mobile_token'),
        AsyncStorage.getItem('sub_fav_routes'),
        AsyncStorage.getItem('sub_fav_stops'),
        AsyncStorage.getItem('sub_recent_searches'),
        AsyncStorage.getItem('sub_notif_prefs'),
      ]);
      if (fRoutes) setFavouriteRoutes(JSON.parse(fRoutes));
      if (fStops) setFavouriteStops(JSON.parse(fStops));
      if (recents) setRecentSearches(JSON.parse(recents));
      if (prefs) setNotifPrefs(JSON.parse(prefs));
      if (token) {
        try {
          const me = await mobileApi.me();
          setUser(me);
        } catch {
          await AsyncStorage.removeItem('sub_mobile_token');
        }
      }
    })();
  }, []);

  const signIn = async (email: string, password: string) => {
    const res = await mobileApi.login(email, password);
    await AsyncStorage.setItem('sub_mobile_token', res.access_token);
    setUser(res.user);
    setGuestMode(false);
  };

  const registerUser = async (name: string, email: string, password: string) => {
    const res = await mobileApi.register(name, email, password);
    await AsyncStorage.setItem('sub_mobile_token', res.access_token);
    setUser(res.user);
    setGuestMode(false);
  };

  const signOut = async () => {
    await AsyncStorage.removeItem('sub_mobile_token');
    setUser(null);
    setGuestMode(false);
  };

  const toggleFavouriteRoute = async (route: any) => {
    const exists = favouriteRoutes.some((r) => r.id === route.id);
    const next = exists
      ? favouriteRoutes.filter((r) => r.id !== route.id)
      : [...favouriteRoutes, route];
    setFavouriteRoutes(next);
    await AsyncStorage.setItem('sub_fav_routes', JSON.stringify(next));
    if (!exists && user) {
      try {
        await mobileApi.createSubscription({
          route_id: route.id,
          notification_preferences: notifPrefs,
        });
      } catch {}
    }
  };

  const toggleFavouriteStop = async (stop: any) => {
    const exists = favouriteStops.some((s) => s.id === stop.id);
    const next = exists
      ? favouriteStops.filter((s) => s.id !== stop.id)
      : [...favouriteStops, stop];
    setFavouriteStops(next);
    await AsyncStorage.setItem('sub_fav_stops', JSON.stringify(next));
    if (!exists && user) {
      try {
        await mobileApi.createSubscription({
          stop_id: stop.id,
          notification_preferences: notifPrefs,
        });
      } catch {}
    }
  };

  const addRecentSearch = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed) return;
    const next = [trimmed, ...recentSearches.filter((item) => item !== trimmed)].slice(0, 6);
    setRecentSearches(next);
    await AsyncStorage.setItem('sub_recent_searches', JSON.stringify(next));
  };

  const updateNotifPrefs = async (prefs: AppContextValue['notifPrefs']) => {
    setNotifPrefs(prefs);
    await AsyncStorage.setItem('sub_notif_prefs', JSON.stringify(prefs));
  };

  return (
    <AppContext.Provider
      value={{
        user,
        guestMode,
        language,
        favouriteRoutes,
        favouriteStops,
        recentSearches,
        notifPrefs,
        setGuestMode,
        setLanguage,
        signIn,
        registerUser,
        signOut,
        toggleFavouriteRoute,
        toggleFavouriteStop,
        addRecentSearch,
        updateNotifPrefs,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useAppStore() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useAppStore must be used inside AppProvider');
  return ctx;
}
