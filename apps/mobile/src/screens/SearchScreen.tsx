import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import { mobileApi } from '../services/api';
import { useAppStore } from '../stores/AppContext';

export const SearchScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { addRecentSearch } = useAppStore();
  const [query, setQuery] = useState('');
  const [buses, setBuses] = useState<any[]>([]);
  const [routes, setRoutes] = useState<any[]>([]);
  const [stops, setStops] = useState<any[]>([]);

  useEffect(() => {
    const t = setTimeout(() => {
      mobileApi.getBuses({ search: query }).then(setBuses).catch(() => {});
      mobileApi.getRoutes(query).then(setRoutes).catch(() => {});
      mobileApi.getStops(query).then(setStops).catch(() => {});
      if (query.trim().length >= 2) addRecentSearch(query);
    }, 250);
    return () => clearTimeout(t);
  }, [query]);

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 16, gap: 14 }}>
      <TextInput
        style={styles.input}
        placeholder="Search Bus ID, Route, or Stop..."
        value={query}
        onChangeText={setQuery}
      />

      <Text style={styles.heading}>Buses ({buses.length})</Text>
      {buses.map((b) => (
        <TouchableOpacity
          key={b.bus_code}
          style={styles.card}
          onPress={() => navigation.navigate('Tracking', { busCode: b.bus_code })}
        >
          <Text style={styles.title}>{b.bus_code} — {b.route_code || 'Unassigned'}</Text>
          <Text style={styles.meta}>
            {b.is_stale ? 'STALE GPS' : `${b.current_speed.toFixed(1)} km/h • ${b.traffic_status}`}
          </Text>
        </TouchableOpacity>
      ))}

      <Text style={styles.heading}>Routes ({routes.length})</Text>
      {routes.map((r) => (
        <TouchableOpacity
          key={r.id}
          style={styles.card}
          onPress={() => navigation.navigate('Tracking', { routeCode: r.route_code })}
        >
          <Text style={styles.title}>{r.route_code} — {r.route_name}</Text>
          <Text style={styles.meta}>{(r.total_distance / 1000).toFixed(2)} km</Text>
        </TouchableOpacity>
      ))}

      <Text style={styles.heading}>Bus Stops ({stops.length})</Text>
      {stops.map((s) => (
        <TouchableOpacity
          key={s.id}
          style={styles.card}
          onPress={() => navigation.navigate('StopInfo', { stopId: s.id })}
        >
          <Text style={styles.title}>{s.stop_name}</Text>
          <Text style={styles.meta}>{s.stop_code} • {s.landmark || 'Mysuru'}</Text>
        </TouchableOpacity>
      ))}
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  input: { backgroundColor: '#FFFFFF', borderWidth: 1, borderColor: '#CBD5E1', borderRadius: 12, padding: 12, fontSize: 15 },
  heading: { fontSize: 14, fontWeight: '800', color: '#0F2544', marginTop: 4 },
  card: { backgroundColor: '#FFFFFF', padding: 13, borderRadius: 10, borderWidth: 1, borderColor: '#E2E8F0' },
  title: { fontSize: 14, fontWeight: '700', color: '#0F2544' },
  meta: { fontSize: 12, color: '#64748B', marginTop: 2 },
});
