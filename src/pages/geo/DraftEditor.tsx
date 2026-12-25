import { useState } from 'react';
import { GeoDraftListItem } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';
import { downloadDoc } from './geoContentUtils';

export default function DraftEditor({
  draft, onBack, onSave, onDelete, isSaving,
}: {
  draft: GeoDraftListItem & { content_md: string };
  onBack: () => void;
  onSave: (data: { title?: string; content_md?: string; status?: string; published_url?: string | null; extra_urls?: string[] }) => void;
  onDelete: () => void;
  isSaving: boolean;
}) {
  const [title, setTitle] = useState(draft.title);
  const [content, setContent] = useState(draft.content_md);
  const [status, setStatus] = useState(draft.status);
  const [publishedUrl, setPublishedUrl] = useState(draft.published_url || '');
  const initExtra = draft.publication_urls?.extra_urls || [];
  const [extraUrls, setExtraUrls] = useState<string[]>(initExtra.length > 0 ? initExtra : ['']);
  const wc = (content.match(/\w+/g) || []).length;

  const addExtraUrl = () => setExtraUrls([...extraUrls, '']);
  const removeExtraUrl = (i: number) => setExtraUrls(extraUrls.filter((_, idx) => idx !== i));
  const setExtraUrl = (i: number, v: string) => {
    const next = [...extraUrls];
    next[i] = v;
    setExtraUrls(next);
  };

  const handleSave = () => {
    if (status === 'published' && !publishedUrl.trim()) {
      toast({
        title: 'Укажите URL публикации',
        description: 'Чтобы отметить статью как опубликованную, нужна ссылка на размещение в интернете.',
        variant: 'destructive',
      });
      return;
    }
    if (status === 'published' && publishedUrl && !/^https?:\/\//i.test(publishedUrl.trim())) {
      toast({
        title: 'Некорректный URL',
        description: 'URL должен начинаться с http:// или https://',
        variant: 'destructive',
      });
      return;
    }
    const filteredExtra = extraUrls.map(s => s.trim()).filter(Boolean);
    onSave({
      title,
      content_md: content,
      status,
      published_url: publishedUrl.trim() || null,
      extra_urls: filteredExtra.length > 0 ? filteredExtra : undefined,
    });
  };

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="flex items-center gap-3 mb-6">
        <Button variant="ghost" size="sm" onClick={onBack}>
          <Icon name="ArrowLeft" size={16} className="mr-1" />
          Назад
        </Button>
        <div className="flex-1" />
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="border rounded-lg h-9 px-2 text-sm">
          <option value="draft">📝 Черновик</option>
          <option value="ready">✅ Готов к публикации</option>
          <option value="published">🚀 Опубликован</option>
          <option value="archived">📦 В архиве</option>
        </select>
        <Button variant="outline" size="sm" onClick={() => downloadDoc(title, content)}>
          <Icon name="Download" size={14} className="mr-1" />
          Word (.doc)
        </Button>
        <Button size="sm" onClick={handleSave} disabled={isSaving}>
          {isSaving ? <Icon name="Loader2" size={14} className="mr-1 animate-spin" /> : <Icon name="Save" size={14} className="mr-1" />}
          Сохранить
        </Button>
        <Button variant="ghost" size="sm" onClick={onDelete}>
          <Icon name="Trash2" size={16} className="text-rose-500" />
        </Button>
      </div>

      {draft.query_text && (
        <div className="text-xs text-slate-500 mb-3">
          <Icon name="Search" size={11} className="inline mr-1" />
          {draft.query_text}
        </div>
      )}

      {(draft.publication_urls?.all?.length || 0) > 1 && (
        <div className="mb-4 p-3 rounded-lg border bg-blue-50 border-blue-200">
          <div className="text-xs font-medium text-blue-800 mb-2">Опубликовано на площадках ({draft.publication_urls!.all.length}):</div>
          <div className="space-y-1">
            {draft.publication_urls!.all.map((url, i) => (
              <a key={i} href={url} target="_blank" rel="noopener noreferrer"
                 className="text-xs text-blue-600 hover:text-blue-800 flex items-center gap-1 truncate"
                 title={url}>
                <Icon name="ExternalLink" size={11} className="flex-shrink-0" />
                <span className="truncate">{url}</span>
              </a>
            ))}
          </div>
        </div>
      )}

      {draft.publication_urls && draft.publication_urls.all.length === 1 && (
        <div className="mb-4 p-2 rounded-lg border bg-blue-50/50 border-blue-100">
          <div className="text-xs text-blue-700 flex items-center gap-1">
            <Icon name="ExternalLink" size={11} className="flex-shrink-0" />
            <span>Публикация:</span>
            <a href={draft.publication_urls.all[0]} target="_blank" rel="noopener noreferrer"
               className="text-blue-600 hover:text-blue-800 truncate" title={draft.publication_urls.all[0]}>
              {draft.publication_urls.all[0].replace(/^https?:\/\//, '')}
            </a>
          </div>
        </div>
      )}

      {!draft.publication_urls && draft.published_url && (
        <div className="mb-4 p-2 rounded-lg border bg-slate-50 border-slate-200">
          <div className="text-xs text-slate-600 flex items-center gap-1">
            <Icon name="ExternalLink" size={11} />
            <a href={draft.published_url} target="_blank" rel="noopener noreferrer"
               className="text-indigo-600 hover:text-indigo-800 truncate" title={draft.published_url}>
              {draft.published_url.replace(/^https?:\/\//, '')}
            </a>
          </div>
        </div>
      )}

      {/* Поле URL — обязательное при статусе "опубликован" */}
      {(status === 'published' || status === 'ready') && (
        <div className={`mb-4 p-3 rounded-lg border ${
          status === 'published'
            ? 'bg-indigo-50 border-indigo-200'
            : 'bg-emerald-50 border-emerald-200'
        }`}>
          <Label htmlFor="published_url" className="flex items-center gap-2 mb-1.5">
            <Icon name="Link2" size={14} className={status === 'published' ? 'text-indigo-600' : 'text-emerald-600'} />
            <span className="font-medium">
              {status === 'published'
                ? 'URL опубликованной статьи (обязательно)'
                : 'URL опубликованной статьи (заполните после публикации)'}
            </span>
          </Label>
          <Input
            id="published_url"
            value={publishedUrl}
            onChange={(e) => setPublishedUrl(e.target.value)}
            placeholder="https://example.com/blog/article-name"
            className="bg-white"
          />

          {/* Дополнительные площадки */}
          <div className="mt-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-600">Другие площадки (необязательно)</span>
              <button type="button" onClick={addExtraUrl}
                className="text-xs text-indigo-600 hover:text-indigo-800 flex items-center gap-1">
                <Icon name="Plus" size={12} /> Добавить
              </button>
            </div>
            {extraUrls.map((u, i) => (
              <div key={i} className="flex items-center gap-1.5">
                <Input
                  value={u}
                  onChange={(e) => setExtraUrl(i, e.target.value)}
                  placeholder="https://example.com/platform/article"
                  className="bg-white text-xs h-8"
                />
                {extraUrls.length > 1 && (
                  <button type="button" onClick={() => removeExtraUrl(i)}
                    className="text-rose-400 hover:text-rose-600 flex-shrink-0">
                    <Icon name="X" size={14} />
                  </button>
                )}
              </div>
            ))}
          </div>

          {status === 'published' && (
            <p className="text-[11px] text-slate-600 mt-1.5">
              💡 После сохранения статья появится в разделе «Публикации»
              и нейросети (GPT-4o, Perplexity Sonar, YandexGPT) автоматически проверят, что она действительно опубликована.
            </p>
          )}
        </div>
      )}

      <Input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        className="text-2xl font-bold border-0 px-0 h-auto py-2 mb-4 focus-visible:ring-0 shadow-none"
        placeholder="Заголовок"
      />

      <div className="text-xs text-slate-400 mb-2">{wc} слов · Markdown</div>

      <Textarea
        value={content}
        onChange={(e) => setContent(e.target.value)}
        className="min-h-[600px] font-mono text-sm leading-relaxed"
      />
    </div>
  );
}
