import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import * as Location from 'expo-location';
import { mobileApi } from '../services/api';
import { useAppStore } from '../stores/AppContext';

export const HomeScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { favouriteRoutes, favouriteStops, recentSearches } = useAppStore();
  const [nearbyStops, setNearbyStops] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [routes, setRoutes] = useState<any[]>([]);

  useEffect(() => {
    mobileApi.getRoutes().then(setRoutes).catch(() => {});
    mobileApi.getNotifications().then((list) => setAlerts(list.slice(0, 3))).catch(() => {});

    (async () => {
      try {
        const { status } = await Location.requestForegroundPermissionsAsync();
        if (status === 'granted') {
          const pos = await Location.getCurrentPositionAsync({});
          const near = await mobileApi.getNearbyStops(pos.coords.latitude, pos.coords.longitude);
          setNearbyStops(near.slice(0, 4));
        } else {
          // Fallback to Mysuru center preview stops when permission denied
          const allStops = await mobileApi.getStops();
          setNearbyStops(allStops.slice(0, 3));
        }
      } catch {
        mobileApi.getStops().then((s) => setNearbyStops(s.slice(0, 3))).catch(() => {});
      }
    })();
  }, []);

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 16, gap: 16 }}>
      <View style={styles.banner}>
        <Text style={styles.bannerTag}>PILOT SIMULATION MODE • MYSURU</Text>
        <Text style={styles.bannerTitle}>Where are you travelling today?</Text>
        <TouchableOpacity style={styles.searchBar} onPress={() => navigation.navigate('Search')}>
          <Text style={styles.searchPlaceholder}>Search bus ID (MY-102), route, or stop...</Text>
        </TouchableOpacity>
      </View>

      {alerts.length > 0 && (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Current Service Alerts</Text>
          {alerts.map((a) => (
            <View key={a.id} style={styles.alertCard}>
              <Text style={styles.alertTitle}>{a.title}</Text>
              <Text style={styles.alertBody}>{a.message}</Text>
            </View>
          ))}
        </View>
      )}

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Mysuru Pilot Corridors</Text>
        {routes.map((r) => (
          <TouchableOpacity
            key={r.id}
            style={styles.card}
            onPress={() => navigation.navigate('Tracking', { routeCode: r.route_code })}
          >
            <Text style={styles.cardTitle}>{r.route_code} — {r.route_name}</Text>
            <Text style={styles.cardMeta}>
              {(r.total_distance / 1000).toFixed(1)} km • Buses: {r.assigned_buses.join(', ') || 'None'}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Nearby / Key Stops</Text>
        {nearbyStops.map((s) => (
          <TouchableOpacity
            key={s.id}
            style={styles.card}
            onPress={() => navigation.navigate('StopInfo', { stopId: s.id })}
          >
            <Text style={styles.cardTitle}>{s.stop_name}</Text>
            <Text style={styles.cardMeta}>
              {s.stop_code} {s.distance_m ? `• ${Math.round(s.distance_m)}m away` : ''}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      {(favouriteRoutes.length > 0 || favouriteStops.length > 0) && (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Your Favourites</Text>
          {favouriteRoutes.map((r) => (
            <TouchableOpacity
              key={r.id}
              style={styles.card}
              onPress={() => navigation.navigate('Tracking', { routeCode: r.route_code })}
            >
              <Text style={styles.cardTitle}>★ {r.route_code} — {r.route_name}</Text>
            </TouchableOpacity>
          ))}
        </View>
      )}

      {recentSearches.length > 0 && (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Recent Searches</Text>
          <Text style={styles.cardMeta}>{recentSearches.join(' • ')}</Text>
        </View>
      )}
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  banner: { backgroundColor: '#0F2544', borderRadius: 16, padding: 18 },
  bannerTag: { color: '#2DD4BF', fontSize: 11, fontWeight: '700', marginBottom: 6 },
  bannerTitle: { color: '#FFFFFF', fontSize: 20, fontWeight: '800', marginBottom: 12 },
  searchBar: { backgroundColor: '#FFFFFF', borderRadius: 10, padding: 12 },
  searchPlaceholder: { color: '#64748B', fontSize: 14 },
  section: { gap: 8 },
  sectionTitle: { fontSize: 15, fontWeight: '800', color: '#0F2544' },
  card: { backgroundColor: '#FFFFFF', padding: 14, borderRadius: 12, borderWidth: 1, borderColor: '#E2E8F0' },
  cardTitle: { fontSize: 14, fontWeight: '700', color: '#0F2544' },
  cardMeta: { fontSize: 12, color: '#64748B', marginTop: 3 },
  alertCard: { backgroundColor: '#FFFBEB', padding: 12, borderRadius: 12, borderWidth: 1, borderColor: '#FDE68A' },
  alertTitle: { fontSize: 13, fontWeight: '700', color: '#92400E' },
  alertBody: { fontSize: 12, color: '#78350F', marginTop: 2 },
});
