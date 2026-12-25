import funcUrls from '../../backend/func2url.json';

const CLOUD_URLS = funcUrls as Record<string, string>;
const LOCAL_BASE = '/api';

const ID_TO_MODULE: Record<string, string> = {};
for (const [mod, url] of Object.entries(CLOUD_URLS)) {
  const id = url.split('/').pop()!;
  ID_TO_MODULE[id] = mod;
}

export function getApiUrl(moduleName: string): string {
  return `${LOCAL_BASE}/${moduleName}`;
}

export function getUrl(funcId: string): string {
  const mod = ID_TO_MODULE[funcId];
  return mod ? `${LOCAL_BASE}/${mod}` : `${LOCAL_BASE}/${funcId}`;
}

export const API = {
  AUTH: getApiUrl('users-sync'),
};
