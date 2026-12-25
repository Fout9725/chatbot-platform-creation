import type { CapacitorConfig } from '@capacitor/cli';

// Нативная оболочка «ИнтеллектПро Бот». Один APK работает для ВСЕХ ботов
// платформы: стартовая страница (www/) спрашивает ссылку/ID бота и переводит
// WebView на https://intellect-pro.online/bot-app/<id>.
const config: CapacitorConfig = {
  appId: 'online.intellectpro.botapp',
  appName: 'ИнтеллектПро Бот',
  webDir: 'www',
  // Серверный URL не задаём: локальный entry-screen → переход на сайт бота.
  server: {
    androidScheme: 'https',
    // Хосты, на которые WebView может уходить с локальной страницы.
    allowNavigation: [
      'intellect-pro.online',
      '*.intellect-pro.online',
      'www.intellect-pro.online',
    ],
    cleartext: false,
  },
  android: {
    backgroundColor: '#0f172a',
    allowMixedContent: false,
    webContentsDebuggingEnabled: false,
  },
  ios: {
    backgroundColor: '#0f172a',
    contentInset: 'automatic',
    allowsLinkPreview: false,
    scrollEnabled: true,
  },
};

export default config;
