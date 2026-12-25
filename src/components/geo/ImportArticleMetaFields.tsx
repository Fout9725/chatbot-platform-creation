import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import Icon from '@/components/ui/icon';
import { GeoQuery } from '@/lib/geo/api';

interface ImportArticleMetaFieldsProps {
  title: string;
  setTitle: (v: string) => void;
  queries: GeoQuery[];
  queryId: string;
  setQueryId: (v: string) => void;
  status: 'draft' | 'ready' | 'published';
  setStatus: (v: 'draft' | 'ready' | 'published') => void;
  publishedUrls: string[];
  setPublishedUrls: (v: string[]) => void;
  keywords: string;
  setKeywords: (v: string) => void;
}

export default function ImportArticleMetaFields({
  title,
  setTitle,
  queries,
  queryId,
  setQueryId,
  status,
  setStatus,
  publishedUrls,
  setPublishedUrls,
  keywords,
  setKeywords,
}: ImportArticleMetaFieldsProps) {
  return (
    <>
      <div>
        <Label htmlFor="imp-title">Заголовок</Label>
        <Input
          id="imp-title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Например: Как мы внедрили CRM за 2 недели"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <Label htmlFor="imp-query">Связать с GEO-запросом (необязательно)</Label>
          <select
            id="imp-query"
            value={queryId}
            onChange={(e) => setQueryId(e.target.value)}
            className="w-full border rounded-lg h-10 px-3 text-sm bg-white"
          >
            <option value="">— не связывать —</option>
            {queries.map((q) => (
              <option key={q.id} value={q.id}>
                {q.text.slice(0, 80)}
              </option>
            ))}
          </select>
        </div>
        <div>
          <Label htmlFor="imp-status">Статус</Label>
          <select
            id="imp-status"
            value={status}
            onChange={(e) => setStatus(e.target.value as 'draft' | 'ready' | 'published')}
            className="w-full border rounded-lg h-10 px-3 text-sm bg-white"
          >
            <option value="draft">📝 Черновик</option>
            <option value="ready">✅ Готов к публикации</option>
            <option value="published">🚀 Опубликован</option>
          </select>
        </div>
      </div>

      {(status === 'published' || status === 'ready') && (
        <div className={`p-3 rounded-lg border ${
          status === 'published'
            ? 'bg-indigo-50 border-indigo-200'
            : 'bg-emerald-50 border-emerald-200'
        }`}>
          <Label className="flex items-center gap-2 mb-1.5">
            <Icon name="Link2" size={14} className={status === 'published' ? 'text-indigo-600' : 'text-emerald-600'} />
            <span className="font-medium">
              {status === 'published'
                ? 'Ссылки на публикацию (обязательно)'
                : 'Ссылки на публикацию (если уже есть)'}
            </span>
          </Label>
          <p className="text-xs text-slate-500 mb-2">Добавьте все площадки, где размещена статья</p>
          <div className="space-y-2">
            {publishedUrls.map((u, i) => (
              <div key={i} className="flex gap-2">
                <Input
                  value={u}
                  onChange={(e) =>
                    setPublishedUrls(publishedUrls.map((x, idx) => (idx === i ? e.target.value : x)))
                  }
                  placeholder={i === 0 ? 'https://vc.ru/...' : 'https://habr.com/...'}
                  className="bg-white"
                />
                {publishedUrls.length > 1 && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => setPublishedUrls(publishedUrls.filter((_, idx) => idx !== i))}
                  >
                    <Icon name="X" size={16} className="text-slate-400" />
                  </Button>
                )}
              </div>
            ))}
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-2"
            onClick={() => setPublishedUrls([...publishedUrls, ''])}
          >
            <Icon name="Plus" size={14} className="mr-1" />
            Ещё площадка
          </Button>
        </div>
      )}

      <div>
        <Label htmlFor="imp-keywords">Ключевые слова (через запятую)</Label>
        <Input
          id="imp-keywords"
          value={keywords}
          onChange={(e) => setKeywords(e.target.value)}
          placeholder="crm, автоматизация, интеграция"
        />
      </div>
    </>
  );
}