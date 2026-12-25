import { useState, useEffect } from 'react';
import Icon from '@/components/ui/icon';
import { getUrl } from '@/config/api';

interface Assistant {
  id: string;
  name: string;
  author: string;
  avatar: string;
  category: string;
  chats: number;
  users: number;
  favorites: number;
  trend: number;
  verified: boolean;
  cover: string;
  description: string;
}

interface Category {
  id: number;
  name: string;
  count: number;
  icon: string;
}

interface ApiResponse {
  assistants: Assistant[];
  categories: Category[];
  total: number;
}

function formatNumber(n: number): string {
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return n.toString();
}

const AssistantsMarketplace = () => {
  const [data, setData] = useState<ApiResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeCategory, setActiveCategory] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const url = activeCategory
          ? `${getUrl('assistants')}?category=${encodeURIComponent(activeCategory)}`
          : getUrl('assistants');
        const r = await fetch(url);
        const d = await r.json();
        setData(d);
      } catch (e) {
        console.error('Failed to load assistants:', e);
      } finally {
        setLoading(false);
      }
    })();
  }, [activeCategory]);

  if (loading) {
    return (
      <div id="assistants-section" className="py-8 text-center">
        <div className="w-6 h-6 border-2 border-neutral-300 border-t-neutral-500 rounded-full animate-spin mx-auto" />
      </div>
    );
  }

  if (!data) return null;

  const topAssistants = [...data.assistants].sort((a, b) => b.chats - a.chats).slice(0, 6);

  return (
    <div id="assistants-section" className="py-8">
      <div className="mb-6">
        <h1 className="text-xl font-semibold text-neutral-900">Ассистенты</h1>
        <p className="text-sm text-neutral-500 mt-1">{data.total} ассистентов</p>
      </div>

      <div className="flex flex-wrap gap-1.5 mb-6">
        <button
          onClick={() => setActiveCategory('')}
          className={`px-3 py-1 text-xs font-medium ${
            !activeCategory ? 'text-neutral-900 bg-neutral-100' : 'text-neutral-500 hover:text-neutral-700'
          }`}
        >
          Все
        </button>
        {data.categories.map((cat) => (
          <button
            key={cat.id}
            onClick={() => setActiveCategory(activeCategory === cat.name ? '' : cat.name)}
            className={`px-3 py-1 text-xs font-medium ${
              activeCategory === cat.name ? 'text-neutral-900 bg-neutral-100' : 'text-neutral-500 hover:text-neutral-700'
            }`}
          >
            {cat.name}
          </button>
        ))}
      </div>

      <div className="space-y-px">
        {topAssistants.map((a) => (
          <div key={a.id} className="flex items-center gap-3 py-2.5 border-b border-neutral-100 last:border-0">
            <div className="w-8 h-8 flex items-center justify-center shrink-0">
              <Icon name="Bot" size={16} className="text-neutral-400" />
            </div>
            <div className="min-w-0 flex-1 flex items-center gap-2">
              <span className="text-sm font-medium text-neutral-900 truncate">{a.name}</span>
              {a.verified && <Icon name="BadgeCheck" size={12} className="text-neutral-300 shrink-0" />}
              <span className="text-xs text-neutral-400 hidden sm:inline">· {a.author}</span>
            </div>
            <span className="text-xs text-neutral-400 whitespace-nowrap">{formatNumber(a.chats)}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

export default AssistantsMarketplace;
