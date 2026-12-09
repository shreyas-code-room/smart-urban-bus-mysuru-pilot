import React, { useEffect } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

export const SplashScreen: React.FC<{ onDone: () => void }> = ({ onDone }) => {
  useEffect(() => {
    const t = setTimeout(onDone, 900);
    return () => clearTimeout(t);
  }, [onDone]);

  return (
    <View style={styles.container}>
      <View style={styles.badge}>
        <Text style={styles.badgeText}>MYSURU PILOT</Text>
      </View>
      <Text style={styles.title}>SMART URBAN BUS</Text>
      <Text style={styles.subtitle}>Connected • Predictable • Sustainable</Text>
      <ActivityIndicator size="large" color="#2DD4BF" style={{ marginTop: 28 }} />
    </View>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0F2544', alignItems: 'center', justifyContent: 'center', padding: 24 },
  badge: { backgroundColor: '#0D9488', paddingHorizontal: 14, paddingVertical: 5, borderRadius: 999, marginBottom: 14 },
  badgeText: { color: '#FFFFFF', fontWeight: '700', fontSize: 11, letterSpacing: 1.2 },
  title: { color: '#FFFFFF', fontSize: 28, fontWeight: '800', letterSpacing: 0.6 },
  subtitle: { color: '#94A3B8', fontSize: 14, marginTop: 6 },
});
