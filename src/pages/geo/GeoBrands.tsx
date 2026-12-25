import { useState, FormEvent, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { geoApi, GeoBrand } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Checkbox } from '@/components/ui/checkbox';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from '@/components/ui/dialog';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

export default function GeoBrands() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ['geo-brands'],
    queryFn: () => geoApi.brands.list(),
  });

  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<GeoBrand | null>(null);
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [urlCheckStatus, setUrlCheckStatus] = useState<'idle' | 'checking' | 'alive' | 'dead'>('idle');
  const [urlCheckError, setUrlCheckError] = useState<string | null>(null);
  const [urlDebounceTimer, setUrlDebounceTimer] = useState<ReturnType<typeof setTimeout> | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<GeoBrand | null>(null);

  const createMut = useMutation({
    mutationFn: geoApi.brands.create,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-brands'] });
      setOpen(false);
      toast({ title: 'Бренд добавлен' });
    },
    onError: (e: Error) => toast({ title: 'Ошибка', description: e.message, variant: 'destructive' }),
  });

  const updateMut = useMutation({
    mutationFn: ({ id, ...data }: { id: string; name: string; aliases: string[]; is_own: boolean }) =>
      geoApi.brands.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-brands'] });
      setEditing(null);
      toast({ title: 'Сохранено' });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => geoApi.brands.remove(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-brands'] });
      toast({ title: 'Бренд удалён' });
    },
  });

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const name = String(fd.get('name') || '').trim();
    const aliases = String(fd.get('aliases') || '').split(',').map(s => s.trim()).filter(Boolean);
    const is_own = fd.get('is_own') === 'on';
    if (!name) return;
    if (editing) {
      updateMut.mutate({ id: editing.id, name, aliases, is_own, website_url: websiteUrl });
    } else {
      createMut.mutate({ name, aliases, is_own, website_url: websiteUrl });
    }
  };

  const handleUrlChange = useCallback((value: string) => {
    setWebsiteUrl(value);
    if (urlDebounceTimer) clearTimeout(urlDebounceTimer);
    const trimmed = value.trim();
    if (!trimmed) {
      setUrlCheckStatus('idle');
      setUrlCheckError(null);
      return;
    }
    // Quick client-side validation
    const looksLikeUrl = /^(https?:\/\/)?[\w.-]+\.[a-z]{2,}(\/.*)?$/i;
    if (!looksLikeUrl.test(trimmed)) {
      setUrlCheckStatus('idle');
      setUrlCheckError(null);
      return;
    }
    setUrlCheckStatus('checking');
    setUrlCheckError(null);
    const timer = setTimeout(async () => {
      try {
        const result = await geoApi.brands.checkWebsite(trimmed);
        if (result.alive) {
          setUrlCheckStatus('alive');
        } else {
          setUrlCheckStatus('dead');
          setUrlCheckError(result.http_status ? `HTTP ${result.http_status}` : 'Нет ответа');
        }
      } catch {
        setUrlCheckStatus('dead');
        setUrlCheckError('Ошибка проверки');
      }
    }, 600);
    setUrlDebounceTimer(timer);
  }, [urlDebounceTimer]);

  const brands = data?.brands || [];
  const ownExists = brands.some(b => b.is_own);

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold">Бренды</h1>
          <p className="text-slate-500 mt-1">Свой бренд и конкуренты для отслеживания</p>
        </div>
        <Dialog open={open || !!editing} onOpenChange={(v) => { if (!v) { setOpen(false); setEditing(null); setWebsiteUrl(''); setUrlCheckStatus('idle'); setUrlCheckError(null); } }}>
          <DialogTrigger asChild>
            <Button onClick={() => { setOpen(true); setWebsiteUrl(''); setUrlCheckStatus('idle'); setUrlCheckError(null); }}>
              <Icon name="Plus" size={16} className="mr-2" />
              Добавить бренд
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{editing ? 'Редактировать бренд' : 'Новый бренд'}</DialogTitle>
            </DialogHeader>
            <form onSubmit={onSubmit} className="space-y-4" key={editing?.id || 'new'}>
              <div>
                <Label htmlFor="name">Название</Label>
                <Input id="name" name="name" defaultValue={editing?.name || ''} required placeholder="Например: Tinkoff" />
              </div>
              <div>
                <Label htmlFor="aliases">Альтернативные названия (через запятую)</Label>
                <Input id="aliases" name="aliases" defaultValue={editing?.aliases.join(', ') || ''} placeholder="Тинькофф, T-Bank" />
              </div>
              <div>
                <Label htmlFor="website_url">Сайт (необязательно)</Label>
                <div className="relative">
                  <Input
                    id="website_url"
                    name="website_url"
                    value={websiteUrl}
                    onChange={(e) => handleUrlChange(e.target.value)}
                    placeholder="https://example.com"
                    className="pr-10"
                  />
                  {urlCheckStatus !== 'idle' && (
                    <div className="absolute right-3 top-1/2 -translate-y-1/2">
                      {urlCheckStatus === 'checking' && (
                        <Icon name="Loader2" size={16} className="text-slate-400 animate-spin" />
                      )}
                      {urlCheckStatus === 'alive' && (
                        <Icon name="CheckCircle2" size={16} className="text-emerald-500" />
                      )}
                      {urlCheckStatus === 'dead' && (
                        <Icon name="XCircle" size={16} className="text-rose-500" title={urlCheckError || 'Сайт недоступен'} />
                      )}
                    </div>
                  )}
                </div>
                {urlCheckError && urlCheckStatus === 'dead' && (
                  <p className="text-xs text-rose-500 mt-1">{urlCheckError}</p>
                )}
                {urlCheckStatus === 'alive' && (
                  <p className="text-xs text-emerald-600 mt-1">Сайт доступен</p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Checkbox id="is_own" name="is_own" defaultChecked={editing?.is_own || (!ownExists && !editing)} />
                <Label htmlFor="is_own" className="cursor-pointer">Это мой бренд</Label>
              </div>
              <DialogFooter>
                <Button type="submit" disabled={createMut.isPending || updateMut.isPending}>
                  {editing ? 'Сохранить' : 'Добавить'}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {isLoading ? (
        <div className="text-slate-500">Загрузка…</div>
      ) : brands.length === 0 ? (
        <div className="bg-white border rounded-2xl p-12 text-center">
          <Icon name="Tag" size={40} className="text-slate-300 mx-auto mb-3" />
          <p className="text-slate-500">Пока нет брендов. Добавьте свой и 3–5 конкурентов.</p>
        </div>
      ) : (
        <div className="bg-white border rounded-2xl divide-y">
          {brands.map((b) => (
            <div key={b.id} className="flex items-center gap-4 p-4">
              <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${b.is_own ? 'bg-indigo-100 text-indigo-600' : 'bg-slate-100 text-slate-500'}`}>
                <Icon name={b.is_own ? 'Crown' : 'Tag'} size={18} />
              </div>
               <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-medium">{b.name}</span>
                  {b.is_own && <span className="text-xs bg-indigo-100 text-indigo-700 px-2 py-0.5 rounded-full">мой</span>}
                  {b.website_url && (
                    <a href={b.website_url} target="_blank" rel="noopener noreferrer" className="text-slate-400 hover:text-indigo-500 flex-shrink-0" title={b.website_url}>
                      <Icon name="ExternalLink" size={14} />
                    </a>
                  )}
                </div>
                {b.aliases.length > 0 && (
                  <div className="text-xs text-slate-500 truncate">также: {b.aliases.join(', ')}</div>
                )}
              </div>
              <Button variant="ghost" size="sm" onClick={() => { setEditing(b); setWebsiteUrl(b.website_url || ''); setUrlCheckStatus('idle'); setUrlCheckError(null); }}>
                <Icon name="Pencil" size={16} />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setConfirmDelete(b)}
              >
                <Icon name="Trash2" size={16} className="text-rose-500" />
              </Button>
            </div>
          ))}
        </div>
      )}

      <Dialog open={!!confirmDelete} onOpenChange={() => setConfirmDelete(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Удалить бренд?</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-500">Бренд «{confirmDelete?.name}» будет удалён безвозвратно.</p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmDelete(null)}>Отмена</Button>
            <Button variant="destructive" onClick={() => { if (confirmDelete) { deleteMut.mutate(confirmDelete.id); setConfirmDelete(null); } }}>Удалить</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
