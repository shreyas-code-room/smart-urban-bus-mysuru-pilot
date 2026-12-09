import React, { useCallback, useEffect, useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { mobileApi, WS_BASE_URL } from '../services/api';

export const NotificationsScreen: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      const list = await mobileApi.getNotifications();
      setItems(list);
    } catch {
      // ignore offline
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;

    const connect = () => {
      try {
        ws = new WebSocket(WS_BASE_URL);
        ws.onopen = () => load();
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            if (msg.event_type === 'notification.created') {
              load();
            }
          } catch {}
        };
        ws.onclose = () => {
          if (!closed) setTimeout(connect, 4000);
        };
      } catch {}
    };
    connect();
    return () => {
      closed = true;
      ws?.close();
    };
  }, [load]);

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={{ padding: 16, gap: 10 }}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={load} />}
    >
      <Text style={styles.heading}>Transit & Delay Notifications</Text>
      {items.length === 0 ? (
        <View style={styles.card}>
          <Text style={styles.meta}>No alerts received yet. Pull to refresh.</Text>
        </View>
      ) : (
        items.map((n) => (
          <View key={n.id} style={styles.card}>
            <View style={styles.rowBetween}>
              <Text style={styles.title}>{n.title}</Text>
              <Text style={styles.badge}>{n.notification_type}</Text>
            </View>
            <Text style={styles.body}>{n.message}</Text>
            <Text style={styles.meta}>
              {new Date(n.sent_at).toLocaleString()} • {n.delivery_status}
              {n.is_simulation ? ' • SIMULATED DEMO' : ''}
            </Text>
          </View>
        ))
      )}
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  heading: { fontSize: 18, fontWeight: '800', color: '#0F2544', marginBottom: 4 },
  card: { backgroundColor: '#FFFFFF', borderRadius: 12, padding: 14, borderWidth: 1, borderColor: '#E2E8F0', gap: 5 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  title: { fontSize: 14, fontWeight: '800', color: '#0F2544', flex: 1 },
  badge: { fontSize: 10, fontWeight: '700', color: '#0D9488', backgroundColor: '#CCFBF1', paddingHorizontal: 7, paddingVertical: 2, borderRadius: 999 },
  body: { fontSize: 13, color: '#334155', lineHeight: 18 },
  meta: { fontSize: 11, color: '#64748B' },
});
