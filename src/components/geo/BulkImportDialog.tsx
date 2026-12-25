import { useRef, useState, ChangeEvent, useCallback } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';
import { geoApi, GeoQuery } from '@/lib/geo/api';
import { MAX_FILE_BYTES, readFileAsMarkdown } from './importArticleParsers';
import { Label } from '@/components/ui/label';

interface BulkImportDialogProps {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  queries: GeoQuery[];
  onCreated?: () => void;
}

interface FileEntry {
  uid: string;
  file: File;
  name: string;
  title: string;
  content: string;
  status: 'pending' | 'parsing' | 'ready' | 'error';
  error?: string;
  queryId: string;
  size: number;
}

let uidCounter = 0;
function nextUid() {
  return `bulk_${++uidCounter}_${Date.now()}`;
}

export default function BulkImportDialog({
  open,
  onOpenChange,
  queries,
  onCreated,
}: BulkImportDialogProps) {
  const qc = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [entries, setEntries] = useState<FileEntry[]>([]);
  const entriesRef = useRef(entries);
  entriesRef.current = entries;

  const reset = () => {
    setEntries([]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const updateEntry = useCallback((uid: string, patch: Partial<FileEntry>) => {
    setEntries(prev => prev.map(e => e.uid === uid ? { ...e, ...patch } : e));
  }, []);

  const timeoutPromise = <T,>(p: Promise<T>, ms: number, label: string) =>
    Promise.race([
      p,
      new Promise<never>((_, reject) =>
        setTimeout(() => reject(new Error(`Превышено время ожидания (${ms / 1000}с) — ${label}`)), ms)
      ),
    ]);

  const processOne = async (entry: FileEntry) => {
    const { file, uid } = entry;
    if (file.size > MAX_FILE_BYTES) {
      updateEntry(uid, { status: 'error', error: 'Файл больше 20 МБ' });
      return;
    }
    try {
      const parsed = await timeoutPromise(readFileAsMarkdown(file), 120000, file.name);
      if (!parsed.content.trim()) throw new Error('Файл не содержит текста');
      updateEntry(uid, {
        title: parsed.title,
        content: parsed.content,
        status: 'ready',
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Ошибка чтения файла';
      updateEntry(uid, { status: 'error', error: msg });
    }
  };

  const parseFiles = async (files: FileList) => {
    const newEntries: FileEntry[] = Array.from(files).map(file => ({
      uid: nextUid(),
      file,
      name: file.name,
      title: '',
      content: '',
      status: 'parsing' as const,
      queryId: '',
      size: file.size,
    }));

    setEntries(prev => [...prev, ...newEntries]);

    const CONCURRENCY = 2;
    for (let i = 0; i < newEntries.length; i += CONCURRENCY) {
      const chunk = newEntries.slice(i, i + CONCURRENCY);
      await Promise.all(chunk.map(processOne));
    }
  };

  const onFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    await parseFiles(files);
    e.target.value = '';
  };

  const removeEntry = (uid: string) => {
    setEntries(prev => prev.filter(e => e.uid !== uid));
  };

  const bulkMut = useMutation({
    mutationFn: async () => {
      const ready = entriesRef.current.filter(e => e.status === 'ready' && e.content.trim());
      if (ready.length === 0) throw new Error('Нет готовых статей для импорта');
      const result = await geoApi.content.bulkCreate(
        ready.map(e => ({
          title: e.title || e.name.replace(/\.[^.]+$/, ''),
          content_md: e.content,
          query_id: e.queryId || null,
        }))
      );
      return { result, readyCount: ready.length };
    },
    onSuccess: ({ result, readyCount }) => {
      qc.invalidateQueries({ queryKey: ['geo-drafts'] });
      qc.invalidateQueries({ queryKey: ['geo-publications'] });
      const errors = readyCount - result.created;
      if (errors > 0) {
        toast({
          title: `Импортировано ${result.created} из ${readyCount}`,
          description: `${errors} не удалось создать на сервере`,
        });
      } else {
        toast({ title: `Импортировано ${result.created} статей` });
      }
      onCreated?.();
      reset();
      onOpenChange(false);
    },
    onError: (e: Error) =>
      toast({ title: 'Ошибка импорта', description: e.message, variant: 'destructive' }),
  });

  const readyCount = entries.filter(e => e.status === 'ready').length;
  const errorCount = entries.filter(e => e.status === 'error').length;
  const parsingCount = entries.filter(e => e.status === 'parsing').length;

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (!v) reset();
        onOpenChange(v);
      }}
    >
      <DialogContent className="max-w-3xl max-h-[80vh] flex flex-col">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Icon name="Upload" size={20} />
            Массовый импорт статей
          </DialogTitle>
          <DialogDescription>
            Загрузите несколько файлов за раз. Поддерживаются: TXT, MD, HTML, DOCX, PDF, PNG, JPG, TIFF, BMP, WEBP.
          </DialogDescription>
        </DialogHeader>

        <div
          className="border-2 border-dashed border-slate-300 rounded-xl p-6 text-center cursor-pointer hover:border-indigo-400 hover:bg-indigo-50/30 transition mb-4"
          onClick={() => fileInputRef.current?.click()}
        >
          <Icon name="FileUp" size={32} className="text-slate-400 mx-auto mb-2" />
          <div className="text-sm font-medium">Нажмите, чтобы выбрать файлы (можно несколько)</div>
          <div className="text-xs text-slate-400 mt-1">
            TXT · Markdown · HTML · DOCX · PDF · PNG · JPG · TIFF · BMP · WEBP (до 20 МБ каждый)
          </div>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept={'.txt,.md,.markdown,.html,.htm,.doc,.docx,.pdf,.png,.jpg,.jpeg,.tiff,.tif,.bmp,.webp'}
            onChange={onFileChange}
            className="hidden"
          />
        </div>

        {parsingCount > 0 && (
          <div className="text-xs text-slate-500 flex items-center gap-2 mb-3">
            <Icon name="Loader2" size={12} className="animate-spin" />
            Разбираю файлы… {parsingCount} осталось
          </div>
        )}

        {entries.length > 0 && (
          <div className="flex-1 overflow-y-auto space-y-2 mb-4">
            {entries.map((entry) => (
              <div
                key={entry.uid}
                className={`flex items-center gap-3 p-3 rounded-lg border text-sm ${
                  entry.status === 'error'
                    ? 'bg-rose-50 border-rose-200'
                    : entry.status === 'ready'
                    ? 'bg-emerald-50 border-emerald-200'
                    : entry.status === 'parsing'
                    ? 'bg-amber-50 border-amber-200'
                    : 'bg-slate-50 border-slate-200'
                }`}
              >
                <Icon
                  name={
                    entry.status === 'ready'
                      ? 'CheckCircle2'
                      : entry.status === 'error'
                      ? 'AlertCircle'
                      : entry.status === 'parsing'
                      ? 'Loader2'
                      : 'File'
                  }
                  size={16}
                  className={
                    entry.status === 'ready'
                      ? 'text-emerald-500'
                      : entry.status === 'error'
                      ? 'text-rose-500'
                      : entry.status === 'parsing'
                      ? 'text-amber-500 animate-spin'
                      : 'text-slate-400'
                  }
                />
                <div className="flex-1 min-w-0">
                  <div className="truncate font-medium">{entry.name}</div>
                  <div className="text-xs text-slate-500">
                    {(entry.size / 1024).toFixed(0)} KB
                    {entry.status === 'ready' && ` · ${entry.content.length.toLocaleString('ru-RU')} симв.`}
                    {entry.status === 'error' && entry.error && ` · ${entry.error}`}
                  </div>
                  {entry.status === 'ready' && (
                    <div className="mt-1">
                      <Label className="text-[10px]">Привязать к запросу</Label>
                      <select
                        value={entry.queryId}
                        onChange={(e) => updateEntry(entry.uid, { queryId: e.target.value })}
                        className="w-full border rounded text-xs h-6 mt-0.5 bg-white"
                      >
                        <option value="">— не привязывать —</option>
                        {queries.map((q) => (
                          <option key={q.id} value={q.id}>{q.text.slice(0, 50)}</option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => removeEntry(entry.uid)}
                  className="flex-shrink-0"
                >
                  <Icon name="X" size={14} className="text-slate-400" />
                </Button>
              </div>
            ))}
          </div>
        )}

        <DialogFooter className="gap-2 flex-col sm:flex-row">
          <div className="flex-1 text-xs text-slate-400 self-center">
            {readyCount > 0 && `${readyCount} готово`}
            {errorCount > 0 && ` · ${errorCount} с ошибками`}
            {parsingCount > 0 && ` · ${parsingCount} разбирается`}
          </div>
          <div className="flex gap-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Отмена
            </Button>
            <Button
              type="button"
              onClick={() => bulkMut.mutate()}
              disabled={bulkMut.isPending || readyCount === 0 || parsingCount > 0}
            >
              {bulkMut.isPending ? (
                <>
                  <Icon name="Loader2" size={16} className="mr-2 animate-spin" />
                  Импорт…
                </>
              ) : (
                <>
                  <Icon name="Upload" size={16} className="mr-2" />
                  Импортировать {readyCount > 0 ? `(${readyCount})` : ''}
                </>
              )}
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
