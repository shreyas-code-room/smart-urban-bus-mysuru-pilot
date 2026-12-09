import React, { useState } from 'react';
import { StyleSheet, Text, TextInput, TouchableOpacity, View, Alert } from 'react-native';
import { useAppStore } from '../stores/AppContext';

const SLIDES = [
  { title: 'Find Your Bus', desc: 'Browse curated Mysuru corridors (MY-R01 to MY-R03) and nearby stops.' },
  { title: 'Track Your Journey', desc: 'Watch buses move live on verified Mysuru OpenStreetMap roads.' },
  { title: 'Receive Traffic Alerts', desc: 'Get instant push notifications when congestion causes delays above 5 minutes.' },
  { title: 'Accurate Arrival Info', desc: 'See baseline vs traffic-adjusted ETAs for every stop.' },
];

export const OnboardingScreen: React.FC = () => {
  const { setGuestMode, signIn, registerUser } = useAppStore();
  const [slideIdx, setSlideIdx] = useState(0);
  const [showAuth, setShowAuth] = useState(false);
  const [isRegister, setIsRegister] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('passenger@mysurusmartbus.in');
  const [password, setPassword] = useState('Passenger@123');

  const handleAuth = async () => {
    try {
      if (isRegister) {
        await registerUser(name || 'Passenger', email, password);
      } else {
        await signIn(email, password);
      }
    } catch (e: any) {
      Alert.alert('Authentication Error', e.message || 'Could not sign in');
    }
  };

  if (showAuth) {
    return (
      <View style={styles.container}>
        <Text style={styles.header}>{isRegister ? 'Create Passenger Account' : 'Passenger Sign In'}</Text>
        {isRegister && (
          <TextInput style={styles.input} placeholder="Full Name" value={name} onChangeText={setName} />
        )}
        <TextInput style={styles.input} placeholder="Email" value={email} onChangeText={setEmail} autoCapitalize="none" />
        <TextInput style={styles.input} placeholder="Password" value={password} onChangeText={setPassword} secureTextEntry />
        <TouchableOpacity style={styles.primaryBtn} onPress={handleAuth}>
          <Text style={styles.primaryBtnText}>{isRegister ? 'Register' : 'Sign In'}</Text>
        </TouchableOpacity>
        <TouchableOpacity onPress={() => setIsRegister(!isRegister)} style={styles.linkBtn}>
          <Text style={styles.linkText}>
            {isRegister ? 'Already have an account? Sign In' : 'New passenger? Create account'}
          </Text>
        </TouchableOpacity>
        <TouchableOpacity onPress={() => setGuestMode(true)} style={styles.linkBtn}>
          <Text style={styles.guestText}>Continue as Guest (Demo Mode)</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <Text style={styles.kicker}>SMART URBAN BUS • MYSURU</Text>
      <View style={styles.card}>
        <Text style={styles.step}>0{slideIdx + 1} / 04</Text>
        <Text style={styles.title}>{SLIDES[slideIdx].title}</Text>
        <Text style={styles.desc}>{SLIDES[slideIdx].desc}</Text>
      </View>
      <View style={styles.row}>
        <TouchableOpacity
          style={styles.secondaryBtn}
          onPress={() => setGuestMode(true)}
        >
          <Text style={styles.secondaryBtnText}>Browse as Guest</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={styles.primaryBtn}
          onPress={() => {
            if (slideIdx < SLIDES.length - 1) setSlideIdx(slideIdx + 1);
            else setShowAuth(true);
          }}
        >
          <Text style={styles.primaryBtnText}>
            {slideIdx < SLIDES.length - 1 ? 'Next' : 'Sign In / Start'}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC', padding: 24, justifyContent: 'center' },
  kicker: { color: '#0D9488', fontWeight: '700', fontSize: 12, marginBottom: 12, letterSpacing: 1 },
  card: { backgroundColor: '#0F2544', borderRadius: 20, padding: 28, marginBottom: 24 },
  step: { color: '#2DD4BF', fontWeight: '700', fontSize: 12, marginBottom: 10 },
  title: { color: '#FFFFFF', fontSize: 24, fontWeight: '800', marginBottom: 8 },
  desc: { color: '#CBD5E1', fontSize: 15, lineHeight: 22 },
  row: { flexDirection: 'row', gap: 12 },
  primaryBtn: { flex: 1, backgroundColor: '#0D9488', padding: 15, borderRadius: 12, alignItems: 'center' },
  primaryBtnText: { color: '#FFFFFF', fontWeight: '700', fontSize: 15 },
  secondaryBtn: { flex: 1, backgroundColor: '#E2E8F0', padding: 15, borderRadius: 12, alignItems: 'center' },
  secondaryBtnText: { color: '#0F2544', fontWeight: '700', fontSize: 15 },
  header: { fontSize: 22, fontWeight: '800', color: '#0F2544', marginBottom: 16 },
  input: { backgroundColor: '#FFFFFF', borderWidth: 1, borderColor: '#CBD5E1', borderRadius: 10, padding: 12, marginBottom: 12 },
  linkBtn: { marginTop: 14, alignItems: 'center' },
  linkText: { color: '#0D9488', fontWeight: '600' },
  guestText: { color: '#475569', fontWeight: '600' },
});
