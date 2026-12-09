import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import MapView, { Marker, Polyline } from 'react-native-maps';
import { mobileApi, WS_BASE_URL } from '../services/api';

export const LiveTrackingScreen: React.FC<{ route: any; navigation: any }> = ({ route, navigation }) => {
  const initialBusCode = route?.params?.busCode as string | undefined;
  const filterRouteCode = route?.params?.routeCode as string | undefined;

  const [buses, setBuses] = useState<any[]>([]);
  const [routes, setRoutes] = useState<any[]>([]);
  const [selectedBus, setSelectedBus] = useState<any | null>(null);
  const [etaSummary, setEtaSummary] = useState<any | null>(null);

  const loadSnapshot = useCallback(async () => {
    const [b, r] = await Promise.all([
      mobileApi.getBuses(filterRouteCode ? { route_code: filterRouteCode } : undefined),
      mobileApi.getRoutes(),
    ]);
    setBuses(b);
    setRoutes(r);
    const chosen =
      (initialBusCode ? b.find((x: any) => x.bus_code === initialBusCode) : null) ||
      (selectedBus ? b.find((x: any) => x.bus_code === selectedBus.bus_code) : null) ||
      b[0] ||
      null;
    setSelectedBus(chosen);
    if (chosen) {
      mobileApi.getBusEta(chosen.bus_code).then(setEtaSummary).catch(() => {});
    }
  }, [filterRouteCode, initialBusCode]);

  useEffect(() => {
    loadSnapshot().catch(() => {});
  }, [loadSnapshot]);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;

    const connect = () => {
      try {
        ws = new WebSocket(WS_BASE_URL);
        ws.onopen = () => loadSnapshot().catch(() => {});
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            if (msg.event_type === 'bus.location.updated') {
              const updated = msg.payload;
              setBuses((prev) => prev.map((b) => (b.bus_code === updated.bus_code ? updated : b)));
              setSelectedBus((prev: any) =>
                prev && prev.bus_code === updated.bus_code ? updated : prev
              );
            }
          } catch {}
        };
        ws.onclose = () => {
          if (!closed) setTimeout(connect, 3000);
        };
      } catch {}
    };
    connect();
    return () => {
      closed = true;
      ws?.close();
    };
  }, []);

  const activeRoute = routes.find((r) => r.route_code === (selectedBus?.route_code || filterRouteCode));
  const polyCoords =
    activeRoute?.route_geojson?.coordinates?.map(([lon, lat]: [number, number]) => ({
      latitude: lat,
      longitude: lon,
    })) || [];

  return (
    <ScrollView style={styles.container}>
      <View style={styles.mapWrap}>
        <MapView
          style={styles.map}
          initialRegion={{
            latitude: 12.326,
            longitude: 76.634,
            latitudeDelta: 0.08,
            longitudeDelta: 0.08,
          }}
        >
          {polyCoords.length > 1 && (
            <Polyline coordinates={polyCoords} strokeColor="#0D9488" strokeWidth={4} />
          )}
          {buses
            .filter((b) => b.latitude != null && b.longitude != null)
            .map((b) => (
              <Marker
                key={b.bus_code}
                coordinate={{ latitude: b.latitude, longitude: b.longitude }}
                title={`${b.bus_code} (${b.route_code || ''})`}
                description={`${b.current_speed.toFixed(1)} km/h • ${b.traffic_status}`}
                pinColor={b.is_stale ? '#64748B' : b.traffic_status === 'NORMAL' ? '#0D9488' : '#DC2626'}
                onPress={() => {
                  setSelectedBus(b);
                  mobileApi.getBusEta(b.bus_code).then(setEtaSummary).catch(() => {});
                }}
              />
            ))}
        </MapView>
      </View>

      <View style={styles.body}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 12 }}>
          {buses.map((b) => (
            <TouchableOpacity
              key={b.bus_code}
              style={[styles.chip, selectedBus?.bus_code === b.bus_code && styles.chipActive]}
              onPress={() => {
                setSelectedBus(b);
                mobileApi.getBusEta(b.bus_code).then(setEtaSummary).catch(() => {});
              }}
            >
              <Text style={[styles.chipText, selectedBus?.bus_code === b.bus_code && { color: '#FFF' }]}>
                {b.bus_code}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

        {selectedBus && (
          <View style={styles.card}>
            <View style={styles.rowBetween}>
              <Text style={styles.title}>{selectedBus.bus_code} • {selectedBus.route_code}</Text>
              <Text style={styles.simBadge}>SIMULATED DEMO</Text>
            </View>
            <Text style={styles.meta}>
              Status: {selectedBus.is_stale ? 'STALE / OFFLINE' : selectedBus.operational_status} •{' '}
              Speed: {selectedBus.current_speed.toFixed(1)} km/h • Traffic: {selectedBus.traffic_status}
            </Text>
            <Text style={styles.meta}>
              Next Stop: {selectedBus.next_stop_name || 'Terminus'} • ETA:{' '}
              {selectedBus.eta_seconds != null
                ? `${Math.max(1, Math.round(selectedBus.eta_seconds / 60))} min`
                : '--'}{' '}
              {selectedBus.delay_seconds >= 300
                ? `(Delayed +${Math.round(selectedBus.delay_seconds / 60)} min)`
                : ''}
            </Text>
            <Text style={styles.timestamp}>
              Last Update:{' '}
              {selectedBus.last_updated_at
                ? new Date(selectedBus.last_updated_at).toLocaleTimeString()
                : 'N/A'}
            </Text>
          </View>
        )}

        {etaSummary?.stops?.length > 0 && (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Upcoming Stops</Text>
            {etaSummary.stops.map((st: any) => (
              <TouchableOpacity
                key={st.stop_id}
                style={styles.stopRow}
                onPress={() => navigation.navigate('StopInfo', { stopId: st.stop_id })}
              >
                <Text style={styles.stopName}>{st.stop_sequence}. {st.stop_name}</Text>
                <Text style={styles.stopEta}>
                  {Math.max(1, Math.round(st.eta_seconds / 60))} min
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        )}
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  mapWrap: { height: 290, width: '100%' },
  map: { flex: 1 },
  body: { padding: 16, gap: 12 },
  chip: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: 999, backgroundColor: '#E2E8F0', marginRight: 8 },
  chipActive: { backgroundColor: '#0F2544' },
  chipText: { fontWeight: '700', color: '#0F2544', fontSize: 12 },
  card: { backgroundColor: '#FFFFFF', borderRadius: 12, padding: 14, borderWidth: 1, borderColor: '#E2E8F0', gap: 6 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  title: { fontSize: 16, fontWeight: '800', color: '#0F2544' },
  simBadge: { fontSize: 10, fontWeight: '700', color: '#92400E', backgroundColor: '#FEF3C7', paddingHorizontal: 8, paddingVertical: 2, borderRadius: 999 },
  meta: { fontSize: 13, color: '#334155' },
  timestamp: { fontSize: 11, color: '#64748B' },
  sectionTitle: { fontSize: 14, fontWeight: '800', color: '#0F2544', marginBottom: 4 },
  stopRow: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 7, borderBottomWidth: 1, borderBottomColor: '#F1F5F9' },
  stopName: { fontSize: 13, color: '#0F2544', fontWeight: '600' },
  stopEta: { fontSize: 13, color: '#0D9488', fontWeight: '800' },
});
