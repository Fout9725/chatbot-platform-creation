export const ACCEPTED = '.txt,.md,.markdown,.html,.htm,.doc,.docx,.pdf,.jpg,.jpeg,.png,.gif,.webp,.rtf,.odt,text/plain,text/markdown,text/html,application/pdf,image/jpeg,image/png,image/gif,image/webp';
export const MAX_FILE_BYTES = 10 * 1024 * 1024;


async function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      const b64 = result.includes(',') ? result.split(',')[1] : result;
      resolve(b64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}


async function parseDocxOnServer(fileDataB64: string, filename: string): Promise<{ text: string }> {
  const token = localStorage.getItem('geo_token');
  const projectId = localStorage.getItem('geo_project_id');
  const res = await fetch(`/api/geo-content?action=parse_file${projectId ? `&project_id=${projectId}` : ''}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { 'X-Auth-Token': token } : {}),
    },
    body: JSON.stringify({ file_data: fileDataB64, filename }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: 'server_error' }));
    throw new Error(err.message || err.error || `HTTP ${res.status}`);
  }
  return res.json();
}


async function extractImageText(file: File): Promise<string> {
  const { createWorker } = await import('tesseract.js');
  const worker = await createWorker('rus+eng');
  const { data } = await worker.recognize(file);
  await worker.terminate();
  return data.text.trim();
}


async function parseFileOnServer(fileDataB64: string, filename: string): Promise<{ text: string }> {
  const token = localStorage.getItem('geo_token');
  const projectId = localStorage.getItem('geo_project_id');
  const res = await fetch(`/api/geo-content?action=parse_file${projectId ? `&project_id=${projectId}` : ''}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { 'X-Auth-Token': token } : {}),
    },
    body: JSON.stringify({ file_data: fileDataB64, filename }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: 'server_error' }));
    throw new Error(err.message || err.error || `HTTP ${res.status}`);
  }
  return res.json();
}

export async function extractPdfText(file: File): Promise<string> {
  const pdfjs = await import('pdfjs-dist');
  const pdfjsWorker = await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
  pdfjs.GlobalWorkerOptions.workerSrc = (pdfjsWorker as { default: string }).default;

  const buf = await file.arrayBuffer();
  const pdf = await pdfjs.getDocument({ data: buf }).promise;
  const parts: string[] = [];
  for (let i = 1; i <= pdf.numPages; i++) {
    const page = await pdf.getPage(i);
    const content = await page.getTextContent();
    const pageText = content.items
      .map((it: unknown) => (it as { str?: string }).str || '')
      .join(' ')
      .replace(/\s{2,}/g, ' ')
      .trim();
    if (pageText) parts.push(pageText);
  }
  return parts
    .join('\n\n')
    .replace(/([.!?])\s+(?=[А-ЯA-Z])/g, '$1\n\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

export function htmlToMarkdown(html: string): string {
  const tmp = document.createElement('div');
  tmp.innerHTML = html;
  tmp.querySelectorAll('script,style,nav,header,footer,noscript').forEach((n) => n.remove());

  const walk = (node: Node): string => {
    if (node.nodeType === Node.TEXT_NODE) {
      return (node.textContent || '').replace(/\s+/g, ' ');
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return '';
    const el = node as HTMLElement;
    const tag = el.tagName.toLowerCase();
    const inner = Array.from(el.childNodes).map(walk).join('');
    switch (tag) {
      case 'h1': return `\n\n# ${inner.trim()}\n\n`;
      case 'h2': return `\n\n## ${inner.trim()}\n\n`;
      case 'h3': return `\n\n### ${inner.trim()}\n\n`;
      case 'h4': return `\n\n#### ${inner.trim()}\n\n`;
      case 'h5':
      case 'h6': return `\n\n##### ${inner.trim()}\n\n`;
      case 'p':
      case 'div':
      case 'section':
      case 'article': return `\n\n${inner.trim()}\n\n`;
      case 'br': return '\n';
      case 'strong':
      case 'b': return `**${inner}**`;
      case 'em':
      case 'i': return `*${inner}*`;
      case 'code': return `\`${inner}\``;
      case 'pre': return `\n\n\`\`\`\n${inner}\n\`\`\`\n\n`;
      case 'a': {
        const href = el.getAttribute('href') || '';
        return href ? `[${inner}](${href})` : inner;
      }
      case 'li': return `- ${inner.trim()}\n`;
      case 'ul':
      case 'ol': return `\n${inner}\n`;
      case 'blockquote': return `\n> ${inner.trim()}\n`;
      case 'img': {
        const src = el.getAttribute('src') || '';
        const alt = el.getAttribute('alt') || '';
        return src ? `![${alt}](${src})` : '';
      }
      default: return inner;
    }
  };

  return walk(tmp).replace(/\n{3,}/g, '\n\n').trim();
}

export async function readFileAsMarkdown(file: File): Promise<{ title: string; content: string }> {
  const name = file.name;
  const baseTitle = name.replace(/\.(txt|md|markdown|html?|docx?|pdf|jpe?g|png|gif|webp|rtf|odt)$/i, '').replace(/[-_]+/g, ' ').trim();
  const ext = (name.split('.').pop() || '').toLowerCase();

  if (ext === 'md' || ext === 'markdown' || ext === 'txt' || file.type === 'text/markdown' || file.type === 'text/plain') {
    const txt = await file.text();
    const firstHeading = txt.match(/^#\s+(.+)$/m);
    return { title: firstHeading ? firstHeading[1].trim() : baseTitle, content: txt };
  }

  if (ext === 'html' || ext === 'htm' || file.type === 'text/html') {
    const txt = await file.text();
    const titleMatch = txt.match(/<title[^>]*>([^<]*)<\/title>/i);
    return { title: (titleMatch?.[1] || baseTitle).trim(), content: htmlToMarkdown(txt) };
  }

  if (ext === 'pdf' || file.type === 'application/pdf') {
    try {
      const text = await extractPdfText(file);
      if (!text || text.length < 30) {
        throw new Error('PDF не содержит распознаваемого текста (возможно, это отсканированный документ — нужен OCR).');
      }
      return { title: baseTitle, content: text };
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      try {
        const b64 = await fileToBase64(file);
        const result = await parseFileOnServer(b64, file.name);
        if (result.text && result.text.length >= 30) {
          return { title: baseTitle, content: result.text };
        }
      } catch (serverErr) {
      }
      throw new Error(`Не удалось извлечь текст из PDF. ${msg}`);
    }
  }

  if (ext === 'docx') {
    try {
      const buf = await file.arrayBuffer();
      const text = await extractDocxText(buf);
      if (text && text.length >= 3) {
        return { title: baseTitle, content: text };
      }
    } catch (_) {}

    try {
      const b64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => { const r = reader.result as string; resolve(r.includes(',') ? r.split(',')[1] : r); };
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
      const token = localStorage.getItem('geo_token');
      const pid = localStorage.getItem('geo_project_id');
      const res = await fetch(`/api/geo-content?action=parse_file${pid ? `&project_id=${pid}` : ''}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { 'X-Auth-Token': token } : {}) },
        body: JSON.stringify({ file_data: b64, filename: file.name }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.text && data.text.length >= 3) {
          return { title: baseTitle, content: data.text };
        }
      }
      const err = await res.json().catch(() => ({}));
      throw new Error(`Не удалось распарсить .docx: ${(err as any).message || (err as any).error || 'неизвестная ошибка сервера'}`);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      throw new Error(`${msg}. Попробуйте сохранить как .txt или .md`);
    }
  }

  if (ext === 'doc') {
    const txt = await file.text().catch(() => '');
    const cleaned = txt.replace(/[^\x20-\x7Eа-яёА-ЯЁ\n\r\t.,!?:;()«»\-—–"'/]/g, ' ').replace(/\s{2,}/g, ' ').trim();
    if (cleaned.length < 50) {
      throw new Error('Старый .doc плохо парсится в браузере. Сохраните файл как .docx, .md или .txt');
    }
    return { title: baseTitle, content: cleaned };
  }

  if (ext === 'jpg' || ext === 'jpeg' || ext === 'png' || ext === 'gif' || ext === 'webp' ||
      file.type.startsWith('image/')) {
    try {
      const text = await extractImageText(file);
      if (!text || text.length < 10) {
        throw new Error('Не удалось распознать текст на изображении');
      }
      return { title: baseTitle, content: text };
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      try {
        const b64 = await fileToBase64(file);
        const result = await parseFileOnServer(b64, file.name);
        if (result.text && result.text.length >= 10) {
          return { title: baseTitle, content: result.text };
        }
      } catch (serverErr) {
      }
      throw new Error(`Не удалось распознать текст на изображении: ${msg}. Попробуйте другой формат`);
    }
  }

  if (ext === 'rtf' || ext === 'odt') {
    try {
      const b64 = await fileToBase64(file);
      const result = await parseFileOnServer(b64, file.name);
      if (result.text && result.text.length >= 30) {
        return { title: baseTitle, content: result.text };
      }
      throw new Error('Файл не содержит достаточно текста');
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      throw new Error(`Не удалось распарсить .${ext}: ${msg}. Попробуйте сохранить как .docx или .txt`);
    }
  }

  const txt = await file.text();
  return { title: baseTitle, content: txt };
}

export async function extractDocxText(buf: ArrayBuffer): Promise<string> {
  const bytes = new Uint8Array(buf);
  const decoder = new TextDecoder('utf-8');
  const view = new DataView(buf);

  const SIG = [0x50, 0x4b, 0x03, 0x04];
  let xmlText = '';
  let relsXml = '';

  for (let i = 0; i < bytes.length - 30; i++) {
    if (bytes[i] !== SIG[0] || bytes[i+1] !== SIG[1] || bytes[i+2] !== SIG[2] || bytes[i+3] !== SIG[3]) continue;
    const compressionMethod = view.getUint16(i + 8, true);
    const compressedSize = view.getUint32(i + 18, true);
    const fileNameLen = view.getUint16(i + 26, true);
    const extraLen = view.getUint16(i + 28, true);
    const nameStart = i + 30;
    const name = decoder.decode(bytes.subarray(nameStart, nameStart + fileNameLen));
    const dataStart = nameStart + fileNameLen + extraLen;
    const compressed = bytes.subarray(dataStart, dataStart + compressedSize);

    const decompress = async (): Promise<string> => {
      if (compressionMethod === 0) return decoder.decode(compressed);
      if (compressionMethod === 8) {
        const ds = new DecompressionStream('deflate-raw');
        const stream = new Blob([compressed]).stream().pipeThrough(ds);
        const arr = await new Response(stream).arrayBuffer();
        return decoder.decode(arr);
      }
      throw new Error(`Unsupported compression: ${compressionMethod}`);
    };

    if (name === 'word/document.xml' && !xmlText) {
      xmlText = await decompress();
    } else if (name === 'word/_rels/document.xml.rels' && !relsXml) {
      relsXml = await decompress();
    }
    if (xmlText && relsXml) break;
  }

  if (!xmlText) throw new Error('word/document.xml not found');

  const rels: Record<string, string> = {};
  if (relsXml) {
    const relRegex = /<Relationship[^>]+Id="(rId\d+)"[^>]+Target="([^"]+)"[^>]*\/?>/gi;
    let rm: RegExpExecArray | null;
    while ((rm = relRegex.exec(relsXml)) !== null) {
      if (rm[2].startsWith('http://') || rm[2].startsWith('https://')) {
        rels[rm[1]] = rm[2];
      }
    }
  }

  let processedXml = xmlText;
  if (Object.keys(rels).length > 0) {
    const hlRegex = /<w:hyperlink[^>]*r:id="(rId\d+)"[^>]*>([\s\S]*?)<\/w:hyperlink>/gi;
    processedXml = processedXml.replace(hlRegex, (_, rid: string, inner: string) => {
      const wtRegex = /<w:t[^>]*>([^<]*)<\/w:t>/gi;
      const parts: string[] = [];
      let m: RegExpExecArray | null;
      while ((m = wtRegex.exec(inner)) !== null) {
        if (m[1]) parts.push(m[1]);
      }
      const linkText = parts.join('').trim();
      const url = rels[rid];
      return url && linkText ? `${linkText} (${url})` : linkText;
    });
  }

  const wtRegex = /<w:t[^>]*>([^<]*)<\/w:t>/gi;
  const wtMatches: string[] = [];
  let m: RegExpExecArray | null;
  while ((m = wtRegex.exec(processedXml)) !== null) {
    if (m[1]) wtMatches.push(m[1]);
  }
  if (wtMatches.length > 0) {
    return wtMatches.join('').replace(/\s+/g, ' ').trim();
  }

  const stripped = xmlText.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  if (stripped) return stripped;

  throw new Error('no_text');
}
