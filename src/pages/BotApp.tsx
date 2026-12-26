import { useState, useEffect, useRef } from 'react';
import { useParams, useSearchParams, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import Icon from '@/components/ui/icon';
import { getApiUrl } from '@/config/api';

interface Msg { role: 'user' | 'bot'; text: string; file?: { name: string; url: string }; attachments?: { kind: 'image' | 'doc'; name: string; mime: string; data_b64: string }[] }
interface Attachment { kind: 'image' | 'doc'; name: string; mime: string; data_b64: string }

const USERBOT_API = getApiUrl('userbot');
const ACCEPT = 'image/*,.pdf,.doc,.docx,.txt,.md,.csv,.xls,.xlsx';
const MAX_BYTES = 8 * 1024 * 1024;

// LLM присылает markdown-заголовки «# Текст» — показываем без #
const cleanMd = (t: string) => t.split('\n').map(l => l.replace(/^#{1,6}\s+/, '')).join('\n');

/** Текст ответа без markdown-разметки и ссылок — для озвучки. */
const cleanForSpeech = (t: string) => cleanMd(t)
  .replace(/```[\s\S]*?```/g, ' ')
  .replace(/`([^`]*)`/g, '$1')
  .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
  .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
  .replace(/https?:\/\/\S+/g, ' ')
  .replace(/[*_~|>#]+/g, ' ')
  .replace(/\s+/g, ' ')
  .trim();

/** Делит текст на куски до ~900 символов по границам предложений. */
const splitForSpeech = (t: string): string[] => {
  if (!t) return [];
  const out: string[] = [];
  let cur = '';
    for (const part of t.match(/[^.!?…]+[.!?…]*\s*/g) || [t]) {
    if (part.length > 1000) {
      if (cur.trim()) { out.push(cur.trim()); cur = ''; }
      for (let i = 0; i < part.length; i += 1000) out.push(part.slice(i, i + 1000).trim());
      continue;
    }
    if (cur.length + part.length > 1000 && cur.trim()) { out.push(cur.trim()); cur = ''; }
    cur += part;
  }
  if (cur.trim()) out.push(cur.trim());
  return out.filter(Boolean);
};

/** Разбирает ссылку на бота, путь /bot-app/<id>/<токен> или просто ID. */
function parseBotLink(raw: string): { id: string; token?: string } | null {
  const s = (raw || '').trim();
  if (!s) return null;
  let id = '';
  let token = '';
  const m = s.match(/bot-app\/(\d+)(?:\/([A-Za-z0-9_-]+))?/);
  if (m) { id = m[1]; token = m[2] || ''; }
  else if (/^\d{1,10}$/.test(s)) id = s;
  else {
    const m2 = s.match(/\/(\d+)\/?$/);
    if (m2) id = m2[1];
  }
  if (!token) {
    const q = s.match(/[?&](?:k|token|key)=([A-Za-z0-9_-]+)/);
    if (q) token = q[1];
  }
  return id ? { id, token } : null;
}

/** Кнопка верхней панели: иконка и короткая подпись в две строки. */
function NavBtn({ icon, label, onClick }: { icon: string; label: string[]; onClick: () => void }) {
  const text = label.join(' ');
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={text}
      title={text}
      className="shrink-0 flex flex-col items-center justify-center w-12 h-12 rounded-lg hover:bg-secondary active:scale-95 transition-colors"
    >
      <Icon name={icon} size={17} />
      <span className="mt-0.5 text-[9px] leading-[10px] text-center text-muted-foreground">
        {label.map((line, i) => <span key={i} className="block">{line}</span>)}
      </span>
    </button>
  );
}

/** Standalone веб-приложение бота: /bot-app/:id — работает без авторизации,
 *  сохраняется на домашний экран (PWA), пароль бота — если владелец задал.
 *  Для ботов типа «ИИ-агент» поддерживаются вложения: фото и документы. */
export default function BotApp() {
  const { id, token: tokenParam } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const botId = Number(id);
  const botToken = tokenParam || searchParams.get('k') || searchParams.get('token') || searchParams.get('key') || '';
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [needPassword, setNeedPassword] = useState(false);
  const [password, setPassword] = useState('');
  const [passwordSaved, setPasswordSaved] = useState(false);
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [botQuery, setBotQuery] = useState('');
  const [pickerError, setPickerError] = useState('');
  const [recentBots, setRecentBots] = useState<{ id: string; token?: string }[]>([]);
  const [recentNames, setRecentNames] = useState<Record<string, string>>({});
  const [botName, setBotName] = useState('');
  const [botDesc, setBotDesc] = useState('');
  const [botType, setBotType] = useState('');
  const [installOpen, setInstallOpen] = useState(false);
  const [linkCopied, setLinkCopied] = useState(false);
  const [copiedMsgIdx, setCopiedMsgIdx] = useState<number | null>(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [updateOpen, setUpdateOpen] = useState(false);
  const [sessions, setSessions] = useState<{ id: string; title: string; createdAt: number; messages: Msg[] }[]>([]);
  const [voiceMode, setVoiceMode] = useState(false);
  const voiceModeRef = useRef(false);
  const [voiceState, setVoiceState] = useState<'idle' | 'listening' | 'thinking' | 'speaking'>('idle');
  const listenTimerRef = useRef<any>(null);
  const listenTimedOutRef = useRef(false);
  const [voiceTranscript, setVoiceTranscript] = useState('');
  const [voiceError, setVoiceError] = useState('');
  const [voiceReply, setVoiceReply] = useState('');
  const lastHeardRef = useRef('');
  const finalSentRef = useRef(false);
  const recognitionRef = useRef<any>(null);
  const ttsAudioRef = useRef<HTMLAudioElement | null>(null);
  const ttsUrlRef = useRef('');
  const ttsRunRef = useRef(0);
  const installEvent = useRef<{ prompt: () => Promise<void> } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const sessionId = useRef(
    localStorage.getItem(`botapp-sid-${botId}`) ||
    (() => { const s = `s${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`; localStorage.setItem(`botapp-sid-${botId}`, s); return s; })()
  );

  /** Недавние боты: список пишет стартовый экран оболочки (ipb_recent),
   *  дополняем его текущим ботом, чтобы список работал и в PWA на iPhone. */
  const readRecent = () => {
    try {
      const arr = JSON.parse(localStorage.getItem('ipb_recent') || '[]');
      if (!Array.isArray(arr)) return [];
      return arr
        .map(item => typeof item === 'string'
          ? { id: item, token: '' }
          : { id: String(item?.id || ''), token: String(item?.token || '') })
        .filter(item => /^\d+$/.test(item.id));
    } catch {
      return [];
    }
  };

  useEffect(() => {
    if (!botId) return;
    try {
      const list = readRecent().filter(b => b.id !== String(botId));
      list.unshift({ id: String(botId), token: botToken });
      localStorage.setItem('ipb_recent', JSON.stringify(list.slice(0, 8)));
    } catch { /* localStorage может быть недоступен */ }
  }, [botId, botToken]);

  // Недавние боты для стартового экрана (когда в ссылке нет ID бота).
  useEffect(() => {
    const list = readRecent();
    setRecentBots(list);
    if (list.length && !botId) void loadRecentNames(list);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const startNewSession = () => {
    // сохранить текущую сессию перед сбросом
    if (messages.length > 0) saveCurrentSession(messages);
    const s = `s${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
    sessionId.current = s;
    try { localStorage.setItem(`botapp-sid-${botId}`, s); } catch { /* noop */ }
    setMessages([]);
    setInput('');
    setAttachments([]);
    setNeedPassword(false);
    setSending(false);
    loadSessions();
  };

  const SESSIONS_KEY = `botapp-sessions-${botId}`;

  const loadSessions = () => {
    try {
      const raw = localStorage.getItem(SESSIONS_KEY);
      const arr = raw ? JSON.parse(raw) : [];
      if (Array.isArray(arr)) setSessions(arr);
    } catch { /* noop */ }
  };

  const persistMessages = (msgs: Msg[]) => {
    try {
      localStorage.setItem(`botapp-msgs-${botId}-${sessionId.current}`, JSON.stringify(msgs));
    } catch { /* noop */ }
  };

  const saveCurrentSession = (msgs: Msg[]) => {
    if (msgs.length === 0) return;
    const title = (msgs.find(m => m.role === 'user')?.text || 'Новая сессия').slice(0, 40);
    setSessions(prev => {
      const existing = prev.find(s => s.id === sessionId.current);
      const updated = existing
        ? prev.map(s => s.id === sessionId.current ? { ...s, title, messages: msgs } : s)
        : [{ id: sessionId.current, title, createdAt: Date.now(), messages: msgs }, ...prev].slice(0, 20);
      try { localStorage.setItem(SESSIONS_KEY, JSON.stringify(updated)); } catch { /* noop */ }
      return updated;
    });
  };

  const restoreSession = (sid: string) => {
    try {
      const raw = localStorage.getItem(`botapp-msgs-${botId}-${sid}`);
      const msgs = raw ? JSON.parse(raw) : [];
      sessionId.current = sid;
      try { localStorage.setItem(`botapp-sid-${botId}`, sid); } catch { /* noop */ }
      setMessages(Array.isArray(msgs) ? msgs : []);
      setHistoryOpen(false);
    } catch { /* noop */ }
  };

  // Восстановить сообщения текущей сессии при открытии
  useEffect(() => {
    if (!botId) return;
    loadSessions();
    try {
      const raw = localStorage.getItem(`botapp-msgs-${botId}-${sessionId.current}`);
      if (raw) {
        const msgs = JSON.parse(raw);
        if (Array.isArray(msgs) && msgs.length) setMessages(msgs);
      }
    } catch { /* noop */ }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [botId]);

  // Сохранять сообщения при изменении
  useEffect(() => {
    if (!botId) return;
    persistMessages(messages);
    if (messages.length > 0) saveCurrentSession(messages);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages]);

  /** Нативный плагин распознавания речи Capacitor. Страница открыта с сайта
   *  (server.url), а не из пакета приложения, поэтому @capacitor/core здесь нет.
   *  Мост даёт только Capacitor.nativePromise(плагин, метод, параметры). */
  const nativeVoice = () => {
    const Cap = (window as any).Capacitor;
    const native = !!Cap && (
      Cap.isNativePlatform?.() === true
      || Cap.getPlatform?.() === 'android'
      || Cap.getPlatform?.() === 'ios'
    );
    if (!native) return { NSR: null as any };
    const plugin = (name: string) => {
      if (Cap.Plugins?.[name]) return Cap.Plugins[name];
      const call = (method: string, options?: any) => {
        if (typeof Cap.nativePromise === 'function') {
          return Promise.resolve(Cap.nativePromise(name, method, options || {}));
        }
        return Promise.reject(new Error('нативный мост ещё не готов'));
      };
      return {
        start: (o?: any) => call('start', o),
        stop: () => call('stop'),
        available: () => call('available'),
        checkPermissions: () => call('checkPermissions'),
        requestPermissions: () => call('requestPermissions'),
        removeAllListeners: () => Promise.resolve(),
      };
    };
    return { NSR: plugin('SpeechRecognition') };
  };

  const voiceFail = (msg: string) => {
    setVoiceError(msg);
    setVoiceState('idle');
  };

  /** Один постоянный аудиоплеер: его «разблокируем» первым касанием, чтобы
   *  звук играл и в приложении (WebView), где автозапуск звука ограничен. */
  const getAudioEl = () => {
    if (!ttsAudioRef.current) {
      const a = new Audio();
      a.preload = 'auto';
      ttsAudioRef.current = a;
    }
    return ttsAudioRef.current;
  };

  const unlockAudio = () => {
    try {
      const a = getAudioEl();
      if (!a.src) {
        a.muted = true;
        a.src = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';
        a.play().then(() => {
          if (a.src.startsWith('data:audio/wav')) { try { a.pause(); } catch { /* noop */ } }
          a.muted = false;
        }).catch(() => { a.muted = false; });
      }
    } catch { /* noop */ }
  };

  const stopSpeaking = () => {
    ttsRunRef.current += 1;
    const a = ttsAudioRef.current;
    if (a) {
      try { a.onended = null; a.onerror = null; a.pause(); } catch { /* noop */ }
      try { a.removeAttribute('src'); a.load(); } catch { /* noop */ }
    }
    if (ttsUrlRef.current) {
      try { URL.revokeObjectURL(ttsUrlRef.current); } catch { /* noop */ }
      ttsUrlRef.current = '';
    }
    try { window.speechSynthesis?.cancel(); } catch { /* noop */ }
  };

  useEffect(() => () => { clearListenTimer(); stopSpeaking(); }, []);
  useEffect(() => { voiceModeRef.current = voiceMode; }, [voiceMode]);
  const clearListenTimer = () => {
    if (listenTimerRef.current) { clearTimeout(listenTimerRef.current); listenTimerRef.current = null; }
  };

  /** Диагностика с телефона в лог сервера. */
  const logClient = (kind: string, extra: Record<string, any> = {}) => {
    try {
      void fetch(USERBOT_API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'client_log', kind, bot_id: botId, ...extra }),
      }).catch(() => { /* noop */ });
    } catch { /* noop */ }
  };

  /** Запрос озвучки к нашему серверу: возвращает файл в base64. */
  const requestSpeech = async (text: string, format: 'mp3' | 'wav' = 'mp3'): Promise<string> => {
    const res = await fetch(USERBOT_API, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        action: 'tts',
        bot_id: botId,
        text,
        format,
        token: botToken || undefined,
        password: passwordSaved ? password : undefined,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data?.ok || !data?.audio) {
      throw new Error(String(data?.error || `сервер ответил ${res.status}`));
    }
    return String(data.audio);
  };

  /** Проигрывает один источник звука; ошибка запуска/декодирования → reject. */
  const playAudio = (src: string) => new Promise<void>((resolve, reject) => {
    const a = getAudioEl();
    a.onended = null;
    a.onerror = null;
    a.onended = () => { resolve(); };
    a.onerror = () => {
      const err: any = new Error('звук не декодируется устройством');
      err.detail = { code: a.error?.code, errMsg: String(a.error?.message || '').slice(0, 120) };
      reject(err);
    };
    a.src = src;
    try { a.load(); } catch { /* noop */ }
    a.play().then(() => undefined).catch((e: any) => {
      const err: any = new Error(String(e?.name || e?.message || e || 'запуск звука запрещён'));
      err.detail = { name: String(e?.name || '') };
      reject(err);
    });
  });

  /** Запасной вариант: голос браузера или устройства, если серверная озвучка
   *  не сработала. В WebView синтеза речи обычно нет — тогда показываем текст ошибки. */
  const speakWeb = (text: string, reason: string) => {
    const hint = 'Озвучка не сработала' + (reason ? `: ${reason}` : '') + '. Проверьте интернет и попробуйте ещё раз.';
    try {
      const synth = window.speechSynthesis;
      const voices = synth?.getVoices?.() || [];
      if (!synth || typeof SpeechSynthesisUtterance === 'undefined' || voices.length === 0) {
        setVoiceState('idle');
        setVoiceError(hint);
        return;
      }
      const u = new SpeechSynthesisUtterance(text);
      u.lang = 'ru-RU';
      u.volume = 1;
      u.onstart = () => setVoiceState('speaking');
      u.onend = () => setVoiceState('idle');
      u.onerror = (ev: any) => {
        setVoiceState('idle');
        setVoiceError(hint + (ev?.error ? ` (${ev.error})` : ''));
      };
      synth.cancel();
      synth.speak(u);
    } catch {
      setVoiceState('idle');
      setVoiceError(hint);
    }
  };

  /** Озвучка ответа: синтез на нашем сервере, звук играет сам чат.
   *  Синтез речи (Google TTS) в настройках телефона не нужен. */
  const speak = (text: string) => {
    stopSpeaking();
    const runId = ttsRunRef.current;
    const chunks = splitForSpeech(cleanForSpeech(text));
    if (!chunks.length) { setVoiceState('idle'); return; }
    setVoiceError('');
    setVoiceState('speaking');
    void (async () => {
      try {
        for (const chunk of chunks) {
          if (ttsRunRef.current !== runId) return;
          let played = false;
          let lastErr: any = null;
          // Сначала mp3 (лёгкий), затем wav (PCM) — его декодирует любой WebView.
          for (const att of [{ fmt: 'mp3' as const, mime: 'audio/mpeg' }, { fmt: 'wav' as const, mime: 'audio/wav' }]) {
            if (ttsRunRef.current !== runId) return;
            const b64 = await requestSpeech(chunk, att.fmt);
            if (ttsRunRef.current !== runId) return;
            const bin = atob(b64);
            const bytes = new Uint8Array(bin.length);
            for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
            const url = URL.createObjectURL(new Blob([bytes], { type: att.mime }));
            ttsUrlRef.current = url;
            try {
              await playAudio(url);
              played = true;
              logClient('tts_ok', { fmt: att.fmt, step: 'blob' });
            } catch (err1: any) {
              logClient('tts_play_error', { fmt: att.fmt, step: 'blob', ...(err1?.detail || {}), msg: String(err1?.message || err1).slice(0, 180) });
              if (ttsRunRef.current !== runId) return;
              try {
                // Второй способ: data URL (в части WebView blob-ссылки не играют)
                await playAudio('data:' + att.mime + ';base64,' + b64);
                played = true;
                logClient('tts_ok', { fmt: att.fmt, step: 'data' });
              } catch (err2: any) {
                logClient('tts_play_error', { fmt: att.fmt, step: 'data', ...(err2?.detail || {}), msg: String(err2?.message || err2).slice(0, 180) });
                lastErr = err2;
              }
            }
            if (ttsUrlRef.current === url) {
              URL.revokeObjectURL(url);
              ttsUrlRef.current = '';
            }
            if (played) break;
            if (ttsRunRef.current !== runId) return;
          }
          if (!played) throw lastErr || new Error('звук не воспроизводится');
        }
        if (ttsRunRef.current === runId) {
          setVoiceState('idle');
          if (voiceModeRef.current) setTimeout(() => { if (voiceModeRef.current) void startListening(); }, 80);
        }
      } catch (e: any) {
        if (ttsRunRef.current !== runId) return;
        const msg = String(e?.message || e?.name || e || '');
        speakWeb(text, msg);
      }
    })();
  };

  const startListening = async () => {
    unlockAudio();
    setVoiceError('');
    setVoiceTranscript('');
    setVoiceReply('');
    lastHeardRef.current = '';
    finalSentRef.current = false;
    listenTimedOutRef.current = false;
    clearListenTimer();
    const { NSR } = nativeVoice();
    if (NSR) {
      setVoiceState('listening');
      try {
        try { await NSR.removeAllListeners?.(); } catch { /* noop */ }
        let perm = await NSR.checkPermissions?.();
        if (perm && perm.speechRecognition !== 'granted') perm = await NSR.requestPermissions?.();
        if (perm && perm.speechRecognition !== 'granted') {
          voiceFail('Нет доступа к микрофону. Разрешите микрофон в настройках телефона для этого приложения.');
          return;
        }
        try {
          const av = await NSR.available?.();
          if (av && av.available === false) {
            voiceFail('На устройстве не включено распознавание речи. Включите Google-распознавание (Android) или «Диктовку» (iPhone).');
            return;
          }
        } catch { /* проверка необязательна */ }
        const res = await NSR.start({ language: 'ru-RU', maxResults: 1, partialResults: false, popup: true, prompt: 'Скажите сообщение' });
        if (listenTimedOutRef.current) { setVoiceState('idle'); return; }
        const text = String(res?.matches?.[0] || '').trim();
        if (text) {
          finalSentRef.current = true;
          lastHeardRef.current = text;
          setVoiceTranscript(text);
          setVoiceState('thinking');
          send(text);
        } else {
          voiceFail('Ничего не расслышал. Нажмите «Слушать» ещё раз.');
        }
      } catch (e: any) {
        const m = String(e?.message || e || '');
        voiceFail('Не удалось распознать речь: ' + (m || 'неизвестная ошибка'));
      }
      return;
    }

    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      voiceFail('Этот браузер не умеет распознавать речь. Откройте чат в Chrome, Яндекс Браузере или в мобильном приложении.');
      return;
    }
    setVoiceState('listening');
    // Явный запрос микрофона: браузер покажет окно разрешения.
    try {
      const stream = await navigator.mediaDevices?.getUserMedia?.({ audio: true });
      stream?.getTracks?.().forEach(t => t.stop());
    } catch {
      voiceFail('Нет доступа к микрофону. Разрешите микрофон в браузере и нажмите «Слушать» снова.');
      return;
    }

    const rec = new SR();
    rec.lang = 'ru-RU';
    rec.interimResults = true;
    rec.continuous = false;
    const armTimer = () => {
      clearListenTimer();
      listenTimerRef.current = setTimeout(() => {
        listenTimedOutRef.current = true;
        try { rec.stop(); } catch { /* noop */ }
      }, 2000);
    };
    rec.onstart = () => { setVoiceState('listening'); armTimer(); };
    rec.onresult = (e: any) => {
      let final = '';
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) final += t;
        else interim += t;
      }
      lastHeardRef.current = (final || interim).trim();
      setVoiceTranscript(lastHeardRef.current);
      clearListenTimer();
      armTimer();
      if (final && !finalSentRef.current) {
        clearListenTimer();
        finalSentRef.current = true;
        try { rec.stop(); } catch { /* noop */ }
        setVoiceState('thinking');
        send(final.trim());
      }
    };
    rec.onerror = (e: any) => {
      const code = String(e?.error || '');
      const map: Record<string, string> = {
        'not-allowed': 'Нет доступа к микрофону. Разрешите микрофон в браузере.',
        'service-not-allowed': 'Браузер запретил сервис распознавания речи.',
        'network': 'Сервис распознавания речи недоступен. Проверьте интернет или откройте приложение.',
        'no-speech': 'Ничего не расслышал. Нажмите «Слушать» ещё раз.',
        'audio-capture': 'Микрофон не найден.',
        'aborted': 'Слушание остановлено.',
      };
      voiceFail(map[code] || ('Ошибка распознавания: ' + (code || 'неизвестно')));
    };
    rec.onend = () => {
      clearListenTimer();
      setVoiceState(prev => (prev === 'listening' ? 'idle' : prev));
      if (listenTimedOutRef.current) {
        listenTimedOutRef.current = false;
        return;
      }
      // Браузер иногда не присылает финальный результат — отправляем то, что услышали.
      const heard = lastHeardRef.current.trim();
      if (!finalSentRef.current && heard) {
        finalSentRef.current = true;
        setVoiceState('thinking');
        send(heard);
      }
    };
    recognitionRef.current = rec;
    try {
      rec.start();
      armTimer();
    } catch (e: any) {
      voiceFail('Не удалось запустить распознавание: ' + String(e?.message || e || ''));
    }
  };

  const stopVoice = () => {
    clearListenTimer();
    const { NSR } = nativeVoice();
    try { NSR?.stop?.(); } catch { /* noop */ }
    try { recognitionRef.current?.abort?.(); } catch { /* noop */ }
    stopSpeaking();
    setVoiceState('idle');
    setVoiceTranscript('');
    setVoiceError('');
  };

  const toggleVoice = () => {
    if (voiceMode) { stopVoice(); setVoiceMode(false); }
    else { unlockAudio(); setVoiceMode(true); setVoiceError(''); }
  };

  const goBack = () => {
    if (window.history.length > 1) window.history.back();
    else navigate('/');
  };

  /** «На экран Домой»: Android/Chrome показывает системное окно сам,
   *  iPhone так не умеет — тогда показываем шаги для Safari. */
  useEffect(() => {
    const onPrompt = (e: Event) => {
      e.preventDefault();
      installEvent.current = e as unknown as { prompt: () => Promise<void> };
    };
    window.addEventListener('beforeinstallprompt', onPrompt);
    return () => window.removeEventListener('beforeinstallprompt', onPrompt);
  }, []);

  const botLink = `${window.location.origin}/bot-app/${botId}${botToken ? `/${encodeURIComponent(botToken)}` : ''}`;
  const ua = navigator.userAgent;
    const isNativeApp = !!(window as any).Capacitor || /Electron/i.test(ua);

  // Уведомление об обновлении: один раз для установленных приложений.
  useEffect(() => {
    if (!isNativeApp) return;
    try {
      if (localStorage.getItem('botapp-update-notified-v2')) return;
    } catch { return; }
    setUpdateOpen(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const isIOS = /iPad|iPhone|iPod/.test(ua) || (/Macintosh/.test(ua) && 'ontouchend' in document);
  const isAndroid = /Android/.test(ua);
  const isSafari = isIOS && /Safari\//.test(ua)
    && !/CriOS|FxiOS|YaBrowser|EdgiOS|OPiOS|Chrome|Firefox|YaSearchBrowser/.test(ua);
  const isStandalone = window.matchMedia('(display-mode: standalone)').matches
    || (navigator as unknown as { standalone?: boolean }).standalone === true;

  const startInstall = async () => {
    setLinkCopied(false);
    const ev = installEvent.current;
    if (ev) {
      try { await ev.prompt(); return; } catch { /* ниже покажем шаги */ }
    }
    setInstallOpen(true);
  };

  const copyBotLink = async () => {
    try {
      await navigator.clipboard.writeText(botLink);
    } catch {
      const el = document.createElement('textarea');
      el.value = botLink;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      el.remove();
    }
    setLinkCopied(true);
  };

  const copyMessage = async (idx: number, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const el = document.createElement('textarea');
      el.value = text;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      el.remove();
    }
    setCopiedMsgIdx(idx);
    setTimeout(() => setCopiedMsgIdx(c => (c === idx ? null : c)), 1500);
  };

  const openBot = (raw: string) => {
    const link = parseBotLink(raw);
    if (!link) {
      setPickerError('Вставьте ссылку или ID бота');
      return;
    }
    window.location.href = `/bot-app/${link.id}${link.token ? `/${encodeURIComponent(link.token)}` : ''}`;
  };

  /** Названия недавних ботов — чтобы в списке было имя, а не только номер. */
  const loadRecentNames = async (list: { id: string; token?: string }[]) => {
    const pairs = await Promise.all(list.map(async b => {
      const params = new URLSearchParams({ action: 'info', bot_id: b.id });
      if (b.token) params.set('k', b.token);
      try {
        const data = await (await fetch(`${USERBOT_API}?${params.toString()}`)).json();
        return [b.id, data?.ok ? String(data.name || '') : ''] as [string, string];
      } catch {
        return [b.id, ''] as [string, string];
      }
    }));
    setRecentNames(Object.fromEntries(pairs));
  };

  const openPicker = () => {
    setPickerError('');
    setBotQuery('');
    const list = readRecent();
    setRecentBots(list);
    setPickerOpen(true);
    void loadRecentNames(list);
  };

  /** Название и описание бота, которого создал пользователь. */
  useEffect(() => {
    if (!botId) return;
    let alive = true;
    const params = new URLSearchParams({ action: 'info', bot_id: String(botId) });
    if (botToken) params.set('k', botToken);
    fetch(`${USERBOT_API}?${params.toString()}`)
      .then(r => r.json())
      .then(data => {
        if (!alive || !data?.ok) return;
        setBotName(String(data.name || ''));
        setBotDesc(String(data.description || ''));
        setBotType(String(data.bot_type || ''));
      })
      .catch(() => { /* без названия останется «ИИ-бот» */ });
    return () => { alive = false; };
  }, [botId, botToken]);

  useEffect(() => {
    document.title = botName ? `${botName} — ИнтеллектПро` : 'Чат с ботом — ИнтеллектПро';

    // PWA для iPhone: отдельный манифест бота со start_url на этот чат, чтобы
    // «На экран Домой» открывало именно бота, а не главную платформы.
    const manifest = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
    const originalManifest = manifest?.href || '';
    const params = new URLSearchParams({ action: 'manifest', bot_id: String(botId) });
    if (botToken) params.set('k', botToken);
    if (manifest) manifest.href = `${USERBOT_API}?${params.toString()}`;

    const metas: { el: HTMLMetaElement; prev: string | null }[] = [];
    const setMeta = (name: string, content: string) => {
      let el = document.querySelector<HTMLMetaElement>(`meta[name="${name}"]`);
      if (!el) {
        el = document.createElement('meta');
        el.name = name;
        document.head.appendChild(el);
      }
      metas.push({ el, prev: el.getAttribute('content') });
      el.content = content;
    };
    setMeta('apple-mobile-web-app-capable', 'yes');
    setMeta('mobile-web-app-capable', 'yes');
    setMeta('apple-mobile-web-app-title', botName || 'ИИ-бот');
    setMeta('apple-mobile-web-app-status-bar-style', 'default');

    return () => {
      if (manifest) manifest.href = originalManifest;
      metas.forEach(({ el, prev }) => {
        if (prev === null) el.remove();
        else el.setAttribute('content', prev);
      });
    };
  }, [botId, botToken, botName]);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, sending]);

  const onPickFiles = async (files: FileList | null) => {
    if (!files) return;
    for (const f of Array.from(files).slice(0, 3 - attachments.length)) {
      if (f.size > MAX_BYTES) {
        setMessages(prev => [...prev, { role: 'bot', text: `Файл «${f.name}» больше 8 МБ — не отправлен.` }]);
        continue;
      }
      const dataUrl = await new Promise<string>((res, rej) => {
        const r = new FileReader();
        r.onload = () => res(String(r.result));
        r.onerror = rej;
        r.readAsDataURL(f);
      });
      const kind: 'image' | 'doc' = f.type.startsWith('image/') ? 'image' : 'doc';
      setAttachments(prev => [...prev, { kind, name: f.name, mime: f.type, data_b64: dataUrl }]);
    }
    if (fileRef.current) fileRef.current.value = '';
  };

  const send = async (text: string) => {
    const msg = text.trim();
    const atts = attachments;
    if ((!msg && atts.length === 0) || sending || !botId) return;
    setMessages(prev => [...prev, { role: 'user', text: msg || `[вложение: ${atts.map(a => a.name).join(', ')}]`, attachments: atts.length ? atts : undefined }]);
    setInput('');
    setAttachments([]);
    setSending(true);
    try {
      const res = await fetch(USERBOT_API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'web_chat',
          bot_id: botId,
          message: msg || 'Проанализируй вложение',
          session_id: sessionId.current,
          password: passwordSaved ? password : undefined,
          token: botToken || undefined,
          attachments: atts.length ? atts.map(a => ({ kind: a.kind, name: a.name, mime: a.mime, data_b64: a.data_b64 })) : undefined,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (data.need_password) {
        setNeedPassword(true);
        setAttachments(atts);
        setInput(msg);
        setMessages(prev => prev.slice(0, -1));
        if (voiceMode) { setVoiceReply('Этот бот защищён паролем. Введите пароль в чате и повторите.'); setVoiceState('idle'); }
        return;
      }
      if (data.reply || data.file) {
        setMessages(prev => [...prev, { role: 'bot', text: data.reply || '', file: data.file }]);
        if (data.reply) setVoiceReply(cleanMd(String(data.reply)));
        else setVoiceReply(data.file ? `Файл: ${data.file.name}` : '');
        if (voiceMode && data.reply) speak(String(data.reply));
        else if (voiceMode) setVoiceState('idle');
      } else if (data.error) {
        setMessages(prev => [...prev, { role: 'bot', text: `Ошибка: ${data.error}` }]);
        if (voiceMode) { setVoiceReply(`Ошибка: ${data.error}`); setVoiceState('idle'); }
      } else if (!res.ok) {
        setMessages(prev => [...prev, { role: 'bot', text: `Ошибка сервера (${res.status}). Попробуйте ещё раз.` }]);
        if (voiceMode) { setVoiceReply(`Ошибка сервера (${res.status}). Попробуйте ещё раз.`); setVoiceState('idle'); }
      } else {
        setMessages(prev => [...prev, { role: 'bot', text: 'Бот не ответил. Попробуйте ещё раз.' }]);
        if (voiceMode) { setVoiceReply('Бот не ответил. Попробуйте ещё раз.'); setVoiceState('idle'); }
      }
    } catch {
      setMessages(prev => [...prev, { role: 'bot', text: 'Нет связи с сервером. Попробуйте позже.' }]);
      if (voiceMode) { setVoiceReply('Нет связи с сервером. Попробуйте позже.'); setVoiceState('idle'); }
    } finally {
      setSending(false);
    }
  };

  const submitPassword = async () => {
    if (!password.trim()) return;
    setPasswordSaved(true);
    setNeedPassword(false);
    const pending = input.trim();
    if (pending || attachments.length) send(pending);
  };

  // Экран выбора бота: приложение открывается по адресу /bot-app без ID бота.
  if (!botId) {
    return (
      <div className="min-h-dvh flex flex-col items-center justify-center bg-background p-4">
        <div className="w-full max-w-sm space-y-3">
          <div className="text-center space-y-1">
            <Icon name="Bot" size={40} className="mx-auto text-primary" />
            <h1 className="text-lg font-semibold">ИнтеллектПро Бот</h1>
            <p className="text-xs text-muted-foreground">
              Вставьте ссылку на бота или его ID — например intellect-pro.online/bot-app/42 или просто 42
            </p>
          </div>
          <div className="flex gap-2">
            <Input
              value={botQuery}
              onChange={e => setBotQuery(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && openBot(botQuery)}
              placeholder="Ссылка или ID бота"
              className="flex-1"
            />
            <Button onClick={() => openBot(botQuery)} disabled={!botQuery.trim()}>Открыть</Button>
          </div>
          {pickerError && <p className="text-xs text-red-600">{pickerError}</p>}
          {recentBots.length > 0 && (
            <div className="space-y-1">
              <div className="text-xs text-muted-foreground">Недавние боты</div>
              {recentBots.map(b => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => openBot(b.id + (b.token ? `/${b.token}` : ''))}
                  className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg border hover:bg-secondary text-sm"
                >
                  <span className="flex items-center gap-2">
                    <Icon name="Bot" size={16} className="text-primary" />
                    <span className="truncate">{recentNames[b.id] || `Бот #${b.id}`}</span>
                  </span>
                  <Icon name="ArrowRight" size={14} className="text-muted-foreground" />
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-dvh flex flex-col bg-background">
      <header className="border-b bg-background/95 backdrop-blur px-1.5 py-1 flex items-center sticky top-0 z-10">
        <NavBtn icon="ArrowLeft" label={['Назад']} onClick={goBack} />
        <div className="flex-1 min-w-0 px-1">
          <div className="font-semibold text-sm truncate" title={botName || 'ИИ-бот'}>
            {botName || 'ИИ-бот'}
          </div>
          <div className="text-[10px] text-muted-foreground truncate">
            {botDesc || 'ИнтеллектПро'}
          </div>
        </div>
        <NavBtn icon="History" label={['История']} onClick={() => { loadSessions(); setHistoryOpen(true); }} />
        <NavBtn icon="RefreshCw" label={['Новая', 'сессия']} onClick={startNewSession} />
        <NavBtn icon={voiceMode ? 'MicOff' : 'Mic'} label={voiceMode ? ['Голос', 'выкл'] : ['Голос', 'вкл']} onClick={toggleVoice} />
        <NavBtn icon="LayoutGrid" label={['Сменить', 'бота']} onClick={openPicker} />
        <NavBtn icon="Download" label={['На экран', 'Домой']} onClick={startInstall} />
        <NavBtn icon="Home" label={['На', 'главную']} onClick={() => navigate('/')} />
      </header>

      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {messages.length === 0 && (
          <div className="text-center text-muted-foreground py-12">
            <Icon name="MessageCircle" size={40} className="mx-auto mb-3 opacity-50" />
            <p>Напишите сообщение — бот ответит</p>
            {(botType === 'ai-agent' || botType === 'ai-employee') && (
              <p className="text-xs mt-1">ИИ-агент понимает документы и изображения</p>
            )}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start items-start gap-1'}`}>
            {m.role === 'bot' && (
              <button onClick={() => copyMessage(i, cleanMd(m.text))} title="Копировать ответ"
                className="mt-2 shrink-0 p-1 rounded-lg text-muted-foreground/60 hover:text-foreground hover:bg-secondary/60 transition-colors">
                <Icon name={copiedMsgIdx === i ? 'Check' : 'Copy'} size={13} />
              </button>
            )}
            <div className={`max-w-[85%] rounded-2xl px-4 py-2 text-sm whitespace-pre-wrap ${
              m.role === 'user' ? 'bg-primary text-primary-foreground' : 'bg-secondary text-foreground'
            }`}>
              {m.role === 'bot' ? cleanMd(m.text) : m.text}
              {m.role === 'user' && m.attachments && m.attachments.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {m.attachments.map((a, j) => (
                    a.kind === 'image' ? (
                      <img key={j} src={a.data_b64} alt={a.name}
                           className="max-w-[200px] max-h-[200px] rounded-lg object-cover border border-primary-foreground/20" />
                    ) : (
                      <span key={j} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-primary-foreground/15 text-xs">
                        <Icon name="FileText" size={12} />
                        <span className="truncate max-w-[140px]">{a.name}</span>
                      </span>
                    )
                  ))}
                </div>
              )}
              {m.file && (
                <a href={`https://intellect-pro.online${m.file.url}`}
                   className="mt-2 flex items-center gap-2 px-3 py-2 rounded-xl bg-primary/10 text-primary hover:bg-primary/20 transition-colors"
                   download={m.file.name}>
                  <Icon name="Download" size={16} />
                  <span className="truncate max-w-[200px]">{m.file.name}</span>
                </a>
              )}
            </div>
          </div>
        ))}
        {sending && (
          <div className="flex justify-start">
            <div className="bg-secondary rounded-2xl px-4 py-2 text-sm text-muted-foreground">печатает…</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {needPassword && (
        <div className="border-t p-4 space-y-2 bg-amber-50">
          <p className="text-sm text-amber-800">Этот бот защищён паролем. Введите пароль:</p>
          <div className="flex gap-2">
            <Input type="password" value={password} onChange={e => setPassword(e.target.value)}
              placeholder="Пароль доступа к боту" className="flex-1" />
            <Button onClick={submitPassword} disabled={!password.trim()}>OK</Button>
          </div>
        </div>
      )}

      {attachments.length > 0 && (
        <div className="px-3 pt-2 flex flex-wrap gap-2">
          {attachments.map((a, i) => (
            <span key={i} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-secondary text-xs">
              <Icon name={a.kind === 'image' ? 'ImagePlus' : 'FileText'} size={12} />
              <span className="max-w-[140px] truncate">{a.name}</span>
              <button onClick={() => setAttachments(prev => prev.filter((_, j) => j !== i))} className="text-muted-foreground hover:text-foreground">
                <Icon name="X" size={12} />
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="border-t p-3 flex gap-2 bg-background items-center">
        <input ref={fileRef} type="file" accept={ACCEPT} multiple className="hidden"
               onChange={e => onPickFiles(e.target.files)} />
        {(botType === 'ai-agent' || botType === 'ai-employee') && (
          <Button variant="outline" size="icon" onClick={() => fileRef.current?.click()}
                  title="Прикрепить фото или документ (ИИ-агент)" disabled={sending}>
            <Icon name="Upload" size={16} />
          </Button>
        )}
        <Input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && send(input)}
          placeholder="Сообщение…"
          className="flex-1"
          disabled={sending}
        />
        <Button onClick={() => send(input)} disabled={sending || (!input.trim() && attachments.length === 0)}>
          <Icon name="Send" size={16} />
        </Button>
      </div>

      {pickerOpen && (
        <div
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Сменить бота"
          onClick={() => setPickerOpen(false)}
        >
          <div
            className="w-full sm:max-w-sm bg-background rounded-t-2xl sm:rounded-2xl p-4 space-y-3"
            onClick={e => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <div className="font-semibold">Сменить бота</div>
              <Button variant="ghost" size="icon" onClick={() => setPickerOpen(false)} aria-label="Закрыть">
                <Icon name="X" size={18} />
              </Button>
            </div>
            <div className="flex gap-2">
              <Input
                value={botQuery}
                onChange={e => setBotQuery(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && openBot(botQuery)}
                placeholder="Ссылка или ID бота"
                className="flex-1"
                autoFocus
              />
              <Button onClick={() => openBot(botQuery)} disabled={!botQuery.trim()}>Открыть</Button>
            </div>
            {pickerError && <p className="text-xs text-red-600">{pickerError}</p>}
            {recentBots.length > 0 && (
              <div className="space-y-1">
                <div className="text-xs text-muted-foreground">Недавние боты</div>
                {recentBots.map(b => (
                  <button
                    key={b.id}
                    type="button"
                    onClick={() => openBot(b.id + (b.token ? `/${b.token}` : ''))}
                    className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg border hover:bg-secondary text-sm"
                  >
                    <span className="flex items-center gap-2">
                      <Icon name="Bot" size={16} className="text-primary" />
                      <span className="truncate">{recentNames[b.id] || `Бот #${b.id}`}</span>
                    </span>
                    <Icon name="ArrowRight" size={14} className="text-muted-foreground" />
                  </button>
                ))}
              </div>
            )}
            <button
              type="button"
              onClick={() => navigate('/')}
              className="w-full text-center text-xs text-muted-foreground hover:text-foreground pt-1"
            >
              Открыть главную платформы
            </button>
          </div>
        </div>
      )}

      {voiceMode && (
        <div className="fixed inset-0 z-40 flex flex-col items-center justify-center bg-background/95 backdrop-blur">
          <div className="relative w-48 h-48 mb-6">
            <div className={`absolute inset-0 rounded-full blur-2xl opacity-60 transition-colors duration-500 ${
              voiceState === 'listening' ? 'bg-blue-500' :
              voiceState === 'thinking' ? 'bg-amber-500' :
              voiceState === 'speaking' ? 'bg-emerald-500' : 'bg-slate-400'
            }`} />
            <div className={`absolute inset-4 rounded-full transition-all duration-300 ${
              voiceState === 'listening' ? 'scale-110 bg-blue-500/80 animate-pulse' :
              voiceState === 'thinking' ? 'scale-100 bg-amber-500/80 animate-spin' :
              voiceState === 'speaking' ? 'scale-125 bg-emerald-500/80' : 'scale-100 bg-slate-400/60'
            }`} />
            <div className="absolute inset-0 flex items-center justify-center">
              <Icon name={voiceState === 'listening' ? 'Mic' : voiceState === 'thinking' ? 'Loader2' : voiceState === 'speaking' ? 'Volume2' : 'Mic'} size={40} className="text-white" />
            </div>
          </div>
          <p className="text-sm text-muted-foreground mb-2">
            {voiceState === 'listening' ? 'Слушаю…' : voiceState === 'thinking' ? 'Думаю…' : voiceState === 'speaking' ? 'Говорю…' : 'Нажмите «Слушать»'}
          </p>
          {voiceTranscript && <p className="text-base text-foreground max-w-xs text-center px-4">{voiceTranscript}</p>}
          {voiceReply && (
            <div className="mt-3 w-full max-w-sm max-h-40 overflow-y-auto rounded-2xl bg-secondary px-4 py-3 text-sm text-foreground whitespace-pre-wrap">
              {voiceReply}
            </div>
          )}
          {voiceError && <p className="text-sm text-red-500 max-w-xs text-center px-4 mt-2">{voiceError}</p>}
          <div className="flex gap-3 mt-6">
            <Button onClick={() => { void startListening(); }} disabled={voiceState !== 'idle'}>
              <Icon name="Mic" size={16} className="mr-2" /> Слушать
            </Button>
            <Button variant="outline" onClick={stopVoice}>
              <Icon name="Square" size={16} className="mr-2" /> Стоп
            </Button>
            <Button variant="ghost" onClick={toggleVoice}>
              <Icon name="X" size={16} className="mr-2" /> Выйти
            </Button>
          </div>
        </div>
      )}

      {updateOpen && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 sm:p-4" role="dialog" aria-modal="true" onClick={() => { try { localStorage.setItem('botapp-update-notified-v2','1'); } catch {} setUpdateOpen(false); }}>
          <div className="w-full sm:max-w-md bg-background rounded-t-2xl sm:rounded-2xl p-4 space-y-3" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <div className="font-semibold">Доступна новая версия</div>
              <Button variant="ghost" size="icon" onClick={() => { try { localStorage.setItem('botapp-update-notified-v2','1'); } catch {} setUpdateOpen(false); }} aria-label="Закрыть"><Icon name="X" size={18} /></Button>
            </div>
            <p className="text-sm text-muted-foreground">
              Голосовой режим и микрофон теперь работают в приложении. Чтобы они заработали, переустановите приложение на новую версию.
            </p>
            <Button className="w-full" onClick={() => { window.location.href = isAndroid ? 'https://intellect-pro.online/downloads/intellectpro-bot.apk' : isIOS ? 'https://intellect-pro.online/bot-app-ios.html' : 'https://intellect-pro.online/downloads/intellectpro-bot-setup.exe'; }}>
              <Icon name="Download" size={16} className="mr-2" /> Скачать новую версию
            </Button>
            <Button variant="outline" className="w-full" onClick={() => { try { localStorage.setItem('botapp-update-notified-v2','1'); } catch {} setUpdateOpen(false); }}>
              Понятно
            </Button>
          </div>
        </div>
      )}

      {historyOpen && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 sm:p-4" role="dialog" aria-modal="true" onClick={() => setHistoryOpen(false)}>
          <div className="w-full sm:max-w-md bg-background rounded-t-2xl sm:rounded-2xl p-4 space-y-3 max-h-[80vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <div className="font-semibold">История сессий</div>
              <Button variant="ghost" size="icon" onClick={() => setHistoryOpen(false)} aria-label="Закрыть"><Icon name="X" size={18} /></Button>
            </div>
            {sessions.length === 0 && <p className="text-sm text-muted-foreground">Сессий пока нет.</p>}
            <div className="space-y-2">
              {sessions.map(s => (
                <button key={s.id} type="button" onClick={() => restoreSession(s.id)}
                  className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg border hover:bg-secondary text-sm text-left">
                  <span className="flex flex-col min-w-0">
                    <span className="truncate font-medium">{s.title}</span>
                    <span className="text-xs text-muted-foreground">{new Date(s.createdAt).toLocaleString('ru-RU')} · {s.messages.length} сообщ.</span>
                  </span>
                  <Icon name="ArrowRight" size={14} className="text-muted-foreground shrink-0" />
                </button>
              ))}
            </div>
            <Button className="w-full" onClick={startNewSession}><Icon name="Plus" size={16} className="mr-2" /> Новая сессия</Button>
          </div>
        </div>
      )}

      {installOpen && (
        <div
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Иконка бота на экране Домой"
          onClick={() => setInstallOpen(false)}
        >
          <div
            className="w-full sm:max-w-sm bg-background rounded-t-2xl sm:rounded-2xl p-4 space-y-3"
            onClick={e => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <div className="font-semibold">Иконка на экране Домой</div>
              <Button variant="ghost" size="icon" onClick={() => setInstallOpen(false)} aria-label="Закрыть">
                <Icon name="X" size={18} />
              </Button>
            </div>

            {isStandalone ? (
              <p className="text-sm text-muted-foreground">
                Вы уже открыли бота как приложение. Иконка есть на экране Домой.
              </p>
            ) : isIOS ? (
              <div className="space-y-2">
                {isSafari ? (
                  <ol className="text-sm space-y-2 list-decimal pl-5">
                    <li>Нажмите <b>«Поделиться»</b> — квадрат со стрелкой вверх внизу Safari.</li>
                    <li>Прокрутите вниз и выберите <b>«На экран Домой' / 'Add to Home Screen'»</b>.</li>
                    <li>Оставьте включённым <b>«Открывать как веб-приложение' / 'Open as Web App'»</b> и нажмите <b>«Добавить»</b>.</li>
                  </ol>
                ) : (
                  <p className="text-sm text-amber-600 dark:text-amber-400">
                    Сейчас открыт не Safari — на iPhone «На экран Домой» работает только из Safari.
                    Скопируйте ссылку и откройте её в Safari.
                  </p>
                )}
                <a
                  href="/bot-app-ios.html"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-indigo-500 hover:underline block"
                >
                  Или установите нативное приложение через SideStore →
                </a>
              </div>
            ) : isAndroid ? (
              <ol className="text-sm space-y-2 list-decimal pl-5">
                <li>Откройте меню браузера (три точки).</li>
                <li>Нажмите <b>«Установить приложение»</b> или <b>«Добавить на главный экран»</b>.</li>
              </ol>
            ) : (
              <p className="text-sm text-muted-foreground">
                Нажмите значок установки в адресной строке браузера.
              </p>
            )}

            <p className="text-xs text-muted-foreground">
              {isIOS
                ? (isSafari
                  ? 'Установите как веб-приложение — иконка будет на экране Домой, с push-уведомлениями.'
                  : 'Для установки откройте эту страницу в Safari → «Поделиться» → «На экран Домой».')
                : 'Иконка откроет этого бота без адресной строки.'}
            </p>

            <div className="space-y-2">
              <Button variant="outline" className="w-full" onClick={copyBotLink}>
                <Icon name={linkCopied ? 'Check' : 'Copy'} size={16} className="mr-2" />
                {linkCopied ? 'Ссылка скопирована' : 'Скопировать ссылку на бота'}
              </Button>
              <Button
                variant="outline"
                className="w-full"
                onClick={() => { window.location.href = `intellectpro://bot-app/${botId}${botToken ? `/${encodeURIComponent(botToken)}` : ''}`; }}
              >
                <Icon name="Smartphone" size={16} className="mr-2" />
                Открыть в приложении
              </Button>
              <Button className="w-full" onClick={startInstall}>
                <Icon name="Download" size={16} className="mr-2" />
                Добавить иконку
              </Button>
            </div>
            <p className="text-[11px] text-muted-foreground break-all">{botLink}</p>
          </div>
        </div>
      )}
    </div>
  );
}
