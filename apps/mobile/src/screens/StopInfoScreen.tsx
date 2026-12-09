import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { mobileApi } from '../services/api';
import { useAppStore } from '../stores/AppContext';

export const StopInfoScreen: React.FC<{ route: any; navigation: any }> = ({ route, navigation }) => {
  const { stopId } = route.params || {};
  const { favouriteStops, toggleFavouriteStop } = useAppStore();
  const [detail, setDetail] = useState<any | null>(null);

  useEffect(() => {
    if (stopId) {
      mobileApi.getStopDetail(stopId).then(setDetail).catch(() => {});
    }
  }, [stopId]);

  if (!detail) {
    return (
      <View style={styles.center}>
        <Text style={styles.meta}>Loading stop details...</Text>
      </View>
    );
  }

  const isFav = favouriteStops.some((s) => s.id === detail.stop.id);

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 16, gap: 14 }}>
      <View style={styles.card}>
        <Text style={styles.title}>{detail.stop.stop_name}</Text>
        <Text style={styles.meta}>
          {detail.stop.stop_code} • {detail.stop.latitude.toFixed(5)}, {detail.stop.longitude.toFixed(5)}
        </Text>
        <TouchableOpacity
          style={styles.favBtn}
          onPress={() => toggleFavouriteStop(detail.stop)}
        >
          <Text style={styles.favBtnText}>
            {isFav ? '★ Saved Stop (Tap to Remove)' : '☆ Save Stop & Subscribe to Alerts'}
          </Text>
        </TouchableOpacity>
      </View>

      <Text style={styles.sectionTitle}>Upcoming Buses</Text>
      {detail.approaching_buses.length === 0 ? (
        <Text style={styles.meta}>No active buses approaching this stop right now.</Text>
      ) : (
        detail.approaching_buses.map((ab: any) => (
          <TouchableOpacity
            key={`${ab.bus_code}-${ab.route_code}`}
            style={styles.card}
            onPress={() => navigation.navigate('Tracking', { busCode: ab.bus_code })}
          >
            <View style={styles.rowBetween}>
              <Text style={styles.busTitle}>{ab.bus_code} ({ab.route_code})</Text>
              <Text style={styles.eta}>
                {ab.eta_seconds != null ? `${Math.max(1, Math.round(ab.eta_seconds / 60))} min` : '--'}
              </Text>
            </View>
            <Text style={styles.meta}>
              Traffic: {ab.traffic_status} • Delay: +{Math.round((ab.delay_seconds || 0) / 60)} min
            </Text>
          </TouchableOpacity>
        ))
      )}
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  card: { backgroundColor: '#FFFFFF', borderRadius: 12, padding: 14, borderWidth: 1, borderColor: '#E2E8F0', gap: 6 },
  title: { fontSize: 18, fontWeight: '800', color: '#0F2544' },
  busTitle: { fontSize: 15, fontWeight: '800', color: '#0F2544' },
  meta: { fontSize: 13, color: '#64748B' },
  sectionTitle: { fontSize: 15, fontWeight: '800', color: '#0F2544' },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  eta: { fontSize: 15, fontWeight: '800', color: '#0D9488' },
  favBtn: { backgroundColor: '#0F2544', padding: 10, borderRadius: 8, alignItems: 'center', marginTop: 6 },
  favBtnText: { color: '#FFFFFF', fontWeight: '700', fontSize: 12 },
});
