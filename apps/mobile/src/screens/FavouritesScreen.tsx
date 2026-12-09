import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Switch, Text, TouchableOpacity, View } from 'react-native';
import { mobileApi } from '../services/api';
import { useAppStore } from '../stores/AppContext';

export const FavouritesScreen: React.FC = () => {
  const {
    favouriteRoutes,
    favouriteStops,
    toggleFavouriteRoute,
    toggleFavouriteStop,
    notifPrefs,
    updateNotifPrefs,
  } = useAppStore();
  const [routes, setRoutes] = useState<any[]>([]);

  useEffect(() => {
    mobileApi.getRoutes().then(setRoutes).catch(() => {});
  }, []);

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 16, gap: 16 }}>
      <Text style={styles.heading}>Saved Routes & Alert Subscriptions</Text>
      {routes.map((r) => {
        const saved = favouriteRoutes.some((f) => f.id === r.id);
        return (
          <View key={r.id} style={styles.card}>
            <View style={styles.rowBetween}>
              <View style={{ flex: 1 }}>
                <Text style={styles.title}>{r.route_code} — {r.route_name}</Text>
                <Text style={styles.meta}>{(r.total_distance / 1000).toFixed(2)} km</Text>
              </View>
              <TouchableOpacity
                style={[styles.btn, saved && styles.btnSaved]}
                onPress={() => toggleFavouriteRoute(r)}
              >
                <Text style={{ color: saved ? '#FFF' : '#0F2544', fontWeight: '700', fontSize: 12 }}>
                  {saved ? 'Subscribed ★' : 'Subscribe ☆'}
                </Text>
              </TouchableOpacity>
            </View>
          </View>
        );
      })}

      {favouriteStops.length > 0 && (
        <View style={{ gap: 8 }}>
          <Text style={styles.heading}>Saved Stops</Text>
          {favouriteStops.map((s) => (
            <View key={s.id} style={styles.card}>
              <View style={styles.rowBetween}>
                <Text style={styles.title}>{s.stop_name}</Text>
                <TouchableOpacity onPress={() => toggleFavouriteStop(s)}>
                  <Text style={{ color: '#DC2626', fontWeight: '700', fontSize: 12 }}>Remove</Text>
                </TouchableOpacity>
              </View>
            </View>
          ))}
        </View>
      )}

      <View style={styles.card}>
        <Text style={styles.heading}>Notification Preferences</Text>
        {[
          ['traffic_delay', 'Traffic Delay Alerts (>5 min)'],
          ['bus_approaching', 'Bus Approaching Stop'],
          ['route_diversion', 'Road Blockage & Diversions'],
          ['recovery', 'Traffic Recovery Updates'],
        ].map(([key, label]) => (
          <View key={key} style={[styles.rowBetween, { paddingVertical: 6 }]}>
            <Text style={styles.meta}>{label}</Text>
            <Switch
              value={(notifPrefs as any)[key]}
              onValueChange={(val) => updateNotifPrefs({ ...notifPrefs, [key]: val })}
            />
          </View>
        ))}
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  heading: { fontSize: 16, fontWeight: '800', color: '#0F2544' },
  card: { backgroundColor: '#FFFFFF', borderRadius: 12, padding: 14, borderWidth: 1, borderColor: '#E2E8F0', gap: 6 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10 },
  title: { fontSize: 14, fontWeight: '700', color: '#0F2544' },
  meta: { fontSize: 12, color: '#64748B' },
  btn: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 8, backgroundColor: '#E2E8F0' },
  btnSaved: { backgroundColor: '#0D9488' },
});
