import type { CapacitorConfig } from '@capacitor/cli';

// Нативная оболочка «ИнтеллектПро Бот». Один APK/IPA работает для ВСЕХ ботов
// платформы. Приложение открывает сайт бота напрямую (server.url), чтобы
// Capacitor-мост и нативные плагины (речь, синтез) были доступны на странице бота.
// Если в ссылке нет ID бота (/bot-app), сайт показывает экран выбора бота.
const config: CapacitorConfig = {
  appId: 'online.intellectpro.botapp',
  appName: 'ИнтеллектПро Бот',
  webDir: 'www',
  server: {
    url: 'https://intellect-pro.online/bot-app/0',
    androidScheme: 'https',
    // Хосты, на которые WebView может уходить со страницы бота.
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
