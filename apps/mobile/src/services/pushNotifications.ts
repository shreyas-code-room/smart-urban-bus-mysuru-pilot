import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';
import { mobileApi } from '../services/api';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

export async function registerForPushNotificationsAsync(): Promise<string | null> {
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('mysuru-transit-alerts', {
      name: 'Mysuru Transit & Delay Alerts',
      importance: Notifications.AndroidImportance.HIGH,
      vibrationPattern: [0, 250, 250, 250],
    });
  }

  const { status: existingStatus } = await Notifications.getPermissionsAsync();
  let finalStatus = existingStatus;
  if (existingStatus !== 'granted') {
    const { status } = await Notifications.requestPermissionsAsync();
    finalStatus = status;
  }
  if (finalStatus !== 'granted') {
    return null;
  }

  let tokenValue = `expo-sim-${Platform.OS}-${Date.now()}`;
  try {
    if (Device.isDevice) {
      // Uses native FCM token on Android when google-services.json is configured, or Expo token
      const deviceToken = await Notifications.getDevicePushTokenAsync();
      if (typeof deviceToken.data === 'string') {
        tokenValue = deviceToken.data;
      }
    }
  } catch {
    // Graceful local simulator fallback
  }

  try {
    await mobileApi.registerDeviceToken(
      tokenValue,
      Platform.OS === 'ios' ? 'ios' : 'android'
    );
  } catch {
    // Backend may be offline during isolated UI preview
  }
  return tokenValue;
}
