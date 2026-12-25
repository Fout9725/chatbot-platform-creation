const { app, BrowserWindow, shell, session } = require('electron');
const path = require('path');

const SITE = 'https://intellect-pro.online';
const PROTO = 'intellectpro';

/** РљРѕРЅРІРµСЂС‚РёСЂСѓРµС‚ intellectpro://bot-app/42/<token> РІ https URL СЃР°Р№С‚Р°. */
function protoToUrl(raw) {
  try {
    const u = new URL(raw);
    if (u.protocol !== PROTO + ':') return null;
    // intellectpro://bot-app/42/tok -> https://intellect-pro.online/bot-app/42/tok
    // intellectpro://open?u=<encoded https url> -> сам https url
    if (u.hostname === 'open') {
      const target = u.searchParams.get('u') || '';
      return target.startsWith(SITE) ? target : null;
    }
    const rest = (u.hostname + u.pathname).replace(/^\/+/, '');
    return rest ? `${SITE}/${rest}${u.search}` : null;
  } catch {
    return null;
  }
}

function findProtoArg(argv) {
  for (const a of argv || []) {
    if (typeof a === 'string' && a.startsWith(PROTO + '://')) return a;
  }
  return null;
}

let mainWin = null;

/** РќР°Р·Р°Рґ РїРѕ РёСЃС‚РѕСЂРёРё РѕРєРЅР°; РµСЃР»Рё РёСЃС‚РѕСЂРёРё РЅРµС‚ вЂ” РЅР° СЃС‚Р°СЂС‚РѕРІС‹Р№ СЌРєСЂР°РЅ РѕР±РѕР»РѕС‡РєРё. */
function goBack(win) {
  const wc = win.webContents;
  if (wc.canGoBack()) wc.goBack();
  else wc.loadFile(path.join(__dirname, 'www', 'index.html'));
}

function createWindow(startUrl) {
  const win = new BrowserWindow({
    width: 460,
    height: 720,
    minWidth: 380,
    minHeight: 560,
    title: 'РРЅС‚РµР»Р»РµРєС‚РџСЂРѕ Р‘РѕС‚',
    autoHideMenuBar: true,
    backgroundColor: '#0f172a',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  mainWin = win;

  if (startUrl) win.loadURL(startUrl);
  else win.loadFile(path.join(__dirname, 'www', 'index.html'));

  // РљРЅРѕРїРєРё В«РЅР°Р·Р°Рґ/РІРїРµСЂС‘РґВ» РјС‹С€Рё Рё Alt+в†ђ/Alt+в†’ вЂ” РёСЃС‚РѕСЂРёСЏ РѕРєРЅР°, РєР°Рє РІ Р±СЂР°СѓР·РµСЂРµ.
  win.on('app-command', (_e, cmd) => {
    if (cmd === 'browser-backward') goBack(win);
    else if (cmd === 'browser-forward' && win.webContents.canGoForward()) win.webContents.goForward();
  });
  win.webContents.on('before-input-event', (event, input) => {
    if (input.type !== 'keyDown' || !input.alt) return;
    if (input.key === 'ArrowLeft') { goBack(win); event.preventDefault(); }
    else if (input.key === 'ArrowRight' && win.webContents.canGoForward()) {
      win.webContents.goForward();
      event.preventDefault();
    }
  });

  // Р’РЅРµС€РЅРёРµ СЃСЃС‹Р»РєРё (РЅРµ intellect-pro.online) вЂ” РІ СЃРёСЃС‚РµРјРЅРѕРј Р±СЂР°СѓР·РµСЂРµ.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith(SITE)) return { action: 'allow' };
    shell.openExternal(url);
    return { action: 'deny' };
  });

  win.on('closed', () => { if (mainWin === win) mainWin = null; });
}

function openFromProtocol(rawUrl) {
  const url = protoToUrl(rawUrl);
  if (!url) return;
  if (mainWin && !mainWin.isDestroyed()) {
    mainWin.loadURL(url);
    if (mainWin.isMinimized()) mainWin.restore();
    mainWin.focus();
  } else {
    createWindow(url);
  }
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', (_e, argv) => {
    const raw = findProtoArg(argv);
    if (raw) openFromProtocol(raw);
    else if (mainWin) { mainWin.focus(); }
  });

  // Р РµРіРёСЃС‚СЂР°С†РёСЏ СЃС…РµРјС‹ intellectpro:// (NSIS-РёРЅСЃС‚Р°Р»Р»СЏС‚РѕСЂ С‚Р°РєР¶Рµ РїСЂРѕРїРёСЃС‹РІР°РµС‚ РµС‘).
  if (process.defaultApp) {
    app.setAsDefaultProtocolClient(PROTO, process.execPath, [path.resolve(process.argv[1])]);
  } else {
    app.setAsDefaultProtocolClient(PROTO);
  }
  // macOS open-url (РЅР° Windows РЅРµ РІС‹Р·С‹РІР°РµС‚СЃСЏ).
  app.on('open-url', (event, url) => { event.preventDefault(); openFromProtocol(url); });

  app.whenReady().then(() => {
    try {
      session.defaultSession.setPermissionRequestHandler((webContents, permission, callback) => {
        if (permission === 'media' || permission === 'audioCapture' || permission === 'microphone') callback(true);
        else callback(false);
      });
      session.defaultSession.setPermissionCheckHandler(() => true);
    } catch (e) { /* noop */ }
    const raw = findProtoArg(process.argv);
    createWindow(raw ? protoToUrl(raw) : null);
    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow(null);
    });
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
  });
}
