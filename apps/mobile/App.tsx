import React, { useEffect, useState } from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { StatusBar } from 'expo-status-bar';
import { AppProvider, useAppStore } from './src/stores/AppContext';
import { registerForPushNotificationsAsync } from './src/services/pushNotifications';
import { SplashScreen } from './src/screens/SplashScreen';
import { OnboardingScreen } from './src/screens/OnboardingScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { SearchScreen } from './src/screens/SearchScreen';
import { LiveTrackingScreen } from './src/screens/LiveTrackingScreen';
import { StopInfoScreen } from './src/screens/StopInfoScreen';
import { NotificationsScreen } from './src/screens/NotificationsScreen';
import { FavouritesScreen } from './src/screens/FavouritesScreen';
import { ProfileScreen } from './src/screens/ProfileScreen';

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

function MainTabs() {
  return (
    <Tab.Navigator
      screenOptions={{
        headerStyle: { backgroundColor: '#0F2544' },
        headerTintColor: '#FFFFFF',
        tabBarActiveTintColor: '#0D9488',
      }}
    >
      <Tab.Screen name="Home" component={HomeScreen} options={{ title: 'Mysuru Bus' }} />
      <Tab.Screen name="Tracking" component={LiveTrackingScreen} options={{ title: 'Live Map' }} />
      <Tab.Screen name="Notifications" component={NotificationsScreen} options={{ title: 'Alerts' }} />
      <Tab.Screen name="Favourites" component={FavouritesScreen} options={{ title: 'Saved' }} />
      <Tab.Screen name="Profile" component={ProfileScreen} options={{ title: 'Settings' }} />
    </Tab.Navigator>
  );
}

function RootNavigator() {
  const { user, guestMode } = useAppStore();
  const [splashDone, setSplashDone] = useState(false);

  useEffect(() => {
    registerForPushNotificationsAsync().catch(() => {});
  }, [user]);

  if (!splashDone) {
    return <SplashScreen onDone={() => setSplashDone(true)} />;
  }

  if (!user && !guestMode) {
    return <OnboardingScreen />;
  }

  return (
    <NavigationContainer>
      <Stack.Navigator
        screenOptions={{
          headerStyle: { backgroundColor: '#0F2544' },
          headerTintColor: '#FFFFFF',
        }}
      >
        <Stack.Screen name="Main" component={MainTabs} options={{ headerShown: false }} />
        <Stack.Screen name="Search" component={SearchScreen} options={{ title: 'Search Transit' }} />
        <Stack.Screen name="StopInfo" component={StopInfoScreen} options={{ title: 'Stop Arrivals' }} />
      </Stack.Navigator>
    </NavigationContainer>
  );
}

export default function App() {
  return (
    <AppProvider>
      <StatusBar style="light" />
      <RootNavigator />
    </AppProvider>
  );
}
