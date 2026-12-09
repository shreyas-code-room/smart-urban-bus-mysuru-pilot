import React from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { useAppStore } from '../stores/AppContext';
import { registerForPushNotificationsAsync } from '../services/pushNotifications';

export const ProfileScreen: React.FC = () => {
  const { user, guestMode, language, setLanguage, signOut } = useAppStore();

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 16, gap: 14 }}>
      <View style={styles.card}>
        <Text style={styles.title}>{user ? user.name : guestMode ? 'Guest Passenger' : 'Passenger'}</Text>
        <Text style={styles.meta}>{user ? `${user.email} (${user.role})` : 'Browsing in Demo Guest Mode'}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Language (i18n Ready)</Text>
        <View style={styles.row}>
          {(['en', 'kn'] as const).map((lang) => (
            <TouchableOpacity
              key={lang}
              style={[styles.langBtn, language === lang && styles.langBtnActive]}
              onPress={() => setLanguage(lang)}
            >
              <Text style={{ color: language === lang ? '#FFF' : '#0F2544', fontWeight: '700' }}>
                {lang === 'en' ? 'English' : 'ಕನ್ನಡ (Ready)'}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>

      <TouchableOpacity
        style={styles.primaryBtn}
        onPress={() => registerForPushNotificationsAsync()}
      >
        <Text style={styles.primaryText}>Register Device for FCM Push Notifications</Text>
      </TouchableOpacity>

      <TouchableOpacity style={styles.logoutBtn} onPress={signOut}>
        <Text style={styles.logoutText}>{user ? 'Logout' : 'Exit Guest Mode'}</Text>
      </TouchableOpacity>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  card: { backgroundColor: '#FFFFFF', borderRadius: 12, padding: 16, borderWidth: 1, borderColor: '#E2E8F0', gap: 6 },
  title: { fontSize: 18, fontWeight: '800', color: '#0F2544' },
  sectionTitle: { fontSize: 14, fontWeight: '800', color: '#0F2544' },
  meta: { fontSize: 13, color: '#64748B' },
  row: { flexDirection: 'row', gap: 10, marginTop: 6 },
  langBtn: { flex: 1, padding: 10, borderRadius: 8, backgroundColor: '#E2E8F0', alignItems: 'center' },
  langBtnActive: { backgroundColor: '#0F2544' },
  primaryBtn: { backgroundColor: '#0D9488', padding: 14, borderRadius: 12, alignItems: 'center' },
  primaryText: { color: '#FFFFFF', fontWeight: '700' },
  logoutBtn: { backgroundColor: '#FEE2E2', padding: 14, borderRadius: 12, alignItems: 'center' },
  logoutText: { color: '#991B1B', fontWeight: '700' },
});
