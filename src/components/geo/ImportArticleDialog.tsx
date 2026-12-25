import { useRef, useState, FormEvent, ChangeEvent } from 'react';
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
import ImportArticleContentTab from './ImportArticleContentTab';
import ImportArticleMetaFields from './ImportArticleMetaFields';

interface ImportArticleDialogProps {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  queries: GeoQuery[];
  onCreated?: (draftId: string) => void;
  defaultTab?: 'paste' | 'file';
}

interface ParsedFile {
  file: File;
  title: string;
  content: string;
}

function createSingle(content: string, title: string, queryId: string | null, keywords: string[], status: string, publishedUrls: string[]) {
  const cleanUrls = publishedUrls.map((u) => u.trim()).filter(Boolean);
  return geoApi.content.create({
    title: title.trim() || 'Без названия',
    content_md: content.trim(),
    query_id: queryId || null,
    target_keywords: keywords,
    status,
    published_url: cleanUrls[0] || null,
    extra_urls: cleanUrls.length > 1 ? cleanUrls.slice(1) : [],
  });
}

export default function ImportArticleDialog({
  open,
  onOpenChange,
  queries,
  onCreated,
  defaultTab = 'paste',
}: ImportArticleDialogProps) {
  const qc = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [tab, setTab] = useState<'paste' | 'file'>(defaultTab);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [keywords, setKeywords] = useState('');
  const [queryId, setQueryId] = useState<string>('');
  const [status, setStatus] = useState<'draft' | 'ready' | 'published'>('ready');
  const [publishedUrls, setPublishedUrls] = useState<string[]>(['']);
  const [pickedFileName, setPickedFileName] = useState<string>('');
  const [parsing, setParsing] = useState(false);
  const [multiFiles, setMultiFiles] = useState<ParsedFile[]>([]);
  const [uploadingIndex, setUploadingIndex] = useState(-1);

  const isMulti = multiFiles.length > 1;

  const reset = () => {
    setTitle('');
    setContent('');
    setKeywords('');
    setQueryId('');
    setStatus('ready');
    setPublishedUrls(['']);
    setPickedFileName('');
    setMultiFiles([]);
    setUploadingIndex(-1);
    setTab(defaultTab);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const importMut = useMutation({
    mutationFn: async () => {
      const trimmedContent = content.trim();
      if (!trimmedContent) throw new Error('Контент пуст');
      const kw = keywords.split(',').map((s) => s.trim()).filter(Boolean);
      const cleanUrls = publishedUrls.map((u) => u.trim()).filter(Boolean);
      if (status === 'published' && cleanUrls.length === 0) {
        throw new Error('Для статуса «Опубликован» обязательно укажите хотя бы один URL публикации');
      }
      const bad = cleanUrls.find((u) => !/^https?:\/\//i.test(u));
      if (bad) throw new Error(`Некорректный URL: ${bad}`);
      const created = await createSingle(content, title, queryId, kw, status, publishedUrls);
      const pubId = (created.draft as { publication_id?: string | null }).publication_id;
      if (pubId) {
        geoApi.publications.check(pubId).catch(() => {});
      }
      return { draftId: created.draft.id, pubId };
    },
    onSuccess: ({ draftId, pubId }) => {
      qc.invalidateQueries({ queryKey: ['geo-drafts'] });
      qc.invalidateQueries({ queryKey: ['geo-publications'] });
      toast({ title: 'Статья добавлена', description: pubId ? 'Запущена проверка нейросетями в разделе «Публикации»' : undefined });
      onCreated?.(draftId);
      reset();
      onOpenChange(false);
    },
    onError: (e: Error) => toast({ title: 'Ошибка импорта', description: e.message, variant: 'destructive' }),
  });

  const onFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;

    const oversized = files.filter((f) => f.size > MAX_FILE_BYTES);
    if (oversized.length) {
      toast({ title: `${oversized.length} файл(ов) > 10 МБ`, variant: 'destructive' });
      e.target.value = '';
      return;
    }

    setPickedFileName(files.length === 1 ? files[0].name : `${files.length} файлов`);
    setParsing(true);

    const parsed: ParsedFile[] = [];
    for (const f of files) {
      try {
        const r = await readFileAsMarkdown(f);
        parsed.push({ file: f, title: r.title, content: r.content });
      } catch (err) {
        toast({ title: `Ошибка: ${f.name}`, description: err instanceof Error ? err.message : String(err), variant: 'destructive' });
      }
    }

    if (parsed.length === 1) {
      setMultiFiles([]);
      if (!title) setTitle(parsed[0].title);
      setContent(parsed[0].content);
    } else if (parsed.length > 1) {
      setMultiFiles(parsed);
      setContent('');
    }

    setParsing(false);
  };

  const uploadAll = async () => {
    let ok = 0;
    let total = multiFiles.length;
    setUploadingIndex(0);
    for (let i = 0; i < multiFiles.length; i++) {
      setUploadingIndex(i);
      try {
        const kw = keywords.split(',').map((s) => s.trim()).filter(Boolean);
        await createSingle(multiFiles[i].content, multiFiles[i].title, queryId, kw, status, publishedUrls);
        ok++;
      } catch (err) {
        toast({ title: `Ошибка: ${multiFiles[i].title}`, description: err instanceof Error ? err.message : String(err), variant: 'destructive' });
      }
    }
    setUploadingIndex(-1);
    qc.invalidateQueries({ queryKey: ['geo-drafts'] });
    qc.invalidateQueries({ queryKey: ['geo-publications'] });
    toast({ title: `Загружено ${ok} из ${total}` });
    if (ok > 0) {
      onCreated?.('batch');
      reset();
      onOpenChange(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    importMut.mutate();
  };

  const wc = (content.match(/\w+/g) || []).length;

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) reset(); onOpenChange(v); }}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Icon name="Upload" size={20} />
            Прикрепить статью
          </DialogTitle>
          <DialogDescription>
            Загрузите текст из файла или вставьте вручную. Можно выбрать несколько файлов сразу.
          </DialogDescription>
        </DialogHeader>

        {isMulti ? (
          <div className="space-y-4">
            <div className="text-sm font-medium text-slate-700">Выбрано {multiFiles.length} файлов:</div>
            <div className="max-h-60 overflow-y-auto border rounded-lg divide-y">
              {multiFiles.map((f, i) => (
                <div key={i} className="p-3 text-sm flex items-start gap-2">
                  <Icon name={uploadingIndex >= 0 && i <= uploadingIndex ? 'Check' : 'FileText'} size={14} className="mt-0.5 flex-shrink-0 text-slate-400" />
                  <div className="min-w-0">
                    <div className="font-medium truncate">{f.title}</div>
                    <div className="text-xs text-slate-400">
                      {f.file.name} · {(f.content.match(/\w+/g) || []).length} слов
                    </div>
                    {uploadingIndex >= 0 && i <= uploadingIndex && (
                      <div className="text-xs text-emerald-600 mt-0.5">Загружено</div>
                    )}
                    {uploadingIndex === i && (
                      <div className="flex items-center gap-1 text-xs text-indigo-600 mt-0.5">
                        <Icon name="Loader2" size={10} className="animate-spin" /> Загрузка…
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
            <Button variant="outline" size="sm" onClick={() => { setMultiFiles([]); setPickedFileName(''); }}>
              <Icon name="X" size={14} className="mr-1" /> Отменить и выбрать один файл
            </Button>
            <DialogFooter className="gap-2">
              <Button variant="outline" onClick={() => onOpenChange(false)}>Отмена</Button>
              <Button onClick={uploadAll} disabled={uploadingIndex >= 0}>
                {uploadingIndex >= 0 ? (
                  <><Icon name="Loader2" size={16} className="mr-2 animate-spin" /> {uploadingIndex + 1}/{multiFiles.length}…</>
                ) : (
                  <><Icon name="Upload" size={16} className="mr-2" /> Загрузить все ({multiFiles.length})</>
                )}
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-4">
            <ImportArticleContentTab
              tab={tab} setTab={setTab}
              content={content} setContent={setContent}
              wc={wc}
              fileInputRef={fileInputRef}
              pickedFileName={pickedFileName}
              parsing={parsing}
              onFileChange={onFileChange}
            />

            <ImportArticleMetaFields
              title={title} setTitle={setTitle}
              queries={queries} queryId={queryId} setQueryId={setQueryId}
              status={status} setStatus={setStatus}
              publishedUrls={publishedUrls} setPublishedUrls={setPublishedUrls}
              keywords={keywords} setKeywords={setKeywords}
            />

            <DialogFooter className="gap-2">
              <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Отмена</Button>
              <Button type="submit" disabled={importMut.isPending || parsing || !content.trim()}>
                {importMut.isPending ? (
                  <><Icon name="Loader2" size={16} className="mr-2 animate-spin" /> Сохранение…</>
                ) : (
                  <><Icon name="Upload" size={16} className="mr-2" /> Прикрепить статью</>
                )}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
