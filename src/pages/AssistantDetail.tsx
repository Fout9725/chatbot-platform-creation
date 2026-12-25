import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';
import SiteFooter from '@/components/landing/SiteFooter';
import AuthModal from '@/components/modals/AuthModal';
import { useAuth } from '@/contexts/AuthContext';
import { getUrl } from '@/config/api';

interface Assistant {
  id: string;
  name: string;
  category: string;
  chats: number;
  users: number;
  favorites: number;
  trend: number;
  verified: boolean;
  description: string;
  model: string;
  system_prompt: string;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

const categoryGradients: Record<string, string> = {
  'Психология': 'from-pink-500 to-rose-600',
  'Бизнес': 'from-blue-600 to-indigo-700',
  'Продуктивность': 'from-emerald-500 to-teal-600',
  'Маркетинг': 'from-amber-500 to-orange-600',
  'Здоровье': 'from-red-500 to-pink-600',
  'Образование': 'from-violet-500 to-purple-600',
  'Развлечения': 'from-orange-500 to-red-600',
  'Копирайтинг': 'from-cyan-500 to-blue-600',
  'Творчество': 'from-fuchsia-500 to-pink-600',
  'Финансы': 'from-green-500 to-emerald-600',
  'Юриспруденция': 'from-indigo-500 to-violet-600',
  'Другое': 'from-slate-500 to-slate-600',
};

function formatNumber(n: number): string {
  if (n >= 1000000) return (n / 1000000).toFixed(1).replace(/\.0$/, '') + 'M';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return n.toString();
}

const AssistantDetail = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const [assistant, setAssistant] = useState<Assistant | null>(null);
  const [loading, setLoading] = useState(true);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    (async () => {
      try {
        const r = await fetch(getUrl('assistants'));
        const d = await r.json();
        const a = d.assistants.find((x: Assistant) => x.id === id);
        if (a) {
          setAssistant(a);
          setMessages([{ role: 'assistant', content: `Привет! Я — "${a.name}". ${a.description}. Чем могу помочь?` }]);
        }
      } catch (e) {
        console.error('Failed to load assistant:', e);
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = async () => {
    const text = input.trim();
    if (!text || sending || !assistant) return;
    setInput('');
    const userMsg: ChatMessage = { role: 'user', content: text };
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);
    try {
      const r = await fetch(getUrl('assistants'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          assistant_id: assistant.id,
          message: text,
          history: messages,
        }),
      });
      const d = await r.json();
      const reply = d.response || 'Не удалось получить ответ';
      setMessages((prev) => [...prev, { role: 'assistant', content: reply }]);
    } catch (e) {
      setMessages((prev) => [...prev, { role: 'assistant', content: 'Ошибка соединения. Попробуйте ещё раз.' }]);
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="w-10 h-10 border-2 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
      </div>
    );
  }

  if (!assistant) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center gap-4">
        <Icon name="SearchX" size={48} className="text-slate-300" />
        <p className="text-slate-500">Ассистент не найден</p>
        <Button variant="outline" onClick={() => navigate('/assistants')}>
          Вернуться к списку
        </Button>
      </div>
    );
  }

  const gradient = categoryGradients[assistant.category] || 'from-slate-400 to-slate-500';

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <header className="sticky top-0 z-50 bg-white border-b border-slate-200">
        <div className="container mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => navigate('/assistants')}>
              <Icon name="ArrowLeft" size={18} className="mr-1" />
              Назад
            </Button>
            <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${gradient} flex items-center justify-center`}>
              <Icon name="Bot" size={16} className="text-white" />
            </div>
            <div>
              <div className="font-semibold text-sm text-slate-900 flex items-center gap-1">
                {assistant.name}
                {assistant.verified && <Icon name="BadgeCheck" size={14} className="text-blue-500" />}
              </div>
              <span className="text-xs text-slate-500">{assistant.category}</span>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span className="flex items-center gap-1">
              <Icon name="MessageCircle" size={12} />
              {formatNumber(assistant.chats)}
            </span>
            <span className="flex items-center gap-1">
              <Icon name="Users" size={12} />
              {formatNumber(assistant.users)}
            </span>
          </div>
        </div>
      </header>

      <div className="flex-1 container mx-auto px-4 py-6 max-w-4xl">
        <div className="bg-white rounded-xl border border-slate-200 min-h-[500px] flex flex-col">
          <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-4 max-h-[60vh]">
            {messages.map((msg, i) => (
              <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : ''}`}>
                {msg.role === 'assistant' && (
                  <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${gradient} flex items-center justify-center shrink-0 mt-0.5`}>
                    <Icon name="Bot" size={15} className="text-white" />
                  </div>
                )}
                <div
                  className={`max-w-[75%] rounded-xl px-4 py-2.5 text-sm leading-relaxed ${
                    msg.role === 'user'
                      ? 'bg-blue-600 text-white'
                      : 'bg-slate-100 text-slate-800'
                  }`}
                >
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>
                {msg.role === 'user' && (
                  <div className="w-8 h-8 rounded-full bg-slate-200 flex items-center justify-center shrink-0 mt-0.5">
                    <Icon name="User" size={15} className="text-slate-500" />
                  </div>
                )}
              </div>
            ))}
            {sending && (
              <div className="flex gap-3">
                <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${gradient} flex items-center justify-center shrink-0`}>
                  <Icon name="Bot" size={15} className="text-white" />
                </div>
                <div className="bg-slate-100 rounded-xl px-4 py-3">
                  <div className="flex gap-1">
                    <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                    <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                    <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                  </div>
                </div>
              </div>
            )}
            <div ref={chatEndRef} />
          </div>

          <div className="border-t border-slate-200 p-4">
            <div className="flex gap-3">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Напишите сообщение..."
                disabled={sending}
                className="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-400 disabled:opacity-50"
              />
              <Button
                onClick={handleSend}
                disabled={!input.trim() || sending}
                className="bg-blue-600 hover:bg-blue-500 text-white px-5"
              >
                <Icon name="Send" size={16} />
              </Button>
            </div>
          </div>
        </div>
      </div>

      <SiteFooter />
      <AuthModal isOpen={isAuthOpen} onClose={() => setIsAuthOpen(false)} />
    </div>
  );
};

export default AssistantDetail;
