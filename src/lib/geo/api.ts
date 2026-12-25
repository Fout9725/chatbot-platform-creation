import { getApiUrl } from '@/config/api';

export const GEO_AUTH_URL = getApiUrl('geo-auth');
export const GEO_BRANDS_URL = getApiUrl('geo-brands');
export const GEO_QUERIES_URL = getApiUrl('geo-queries');
export const GEO_POLL_URL = getApiUrl('geo-poll');
export const GEO_ANALYTICS_URL = getApiUrl('geo-analytics');
export const GEO_CONTENT_URL = getApiUrl('geo-content');
export const GEO_PUBS_URL = getApiUrl('geo-publications');
export const GEO_SETTINGS_URL = getApiUrl('geo-settings');
export const GEO_PROJECTS_URL = getApiUrl('geo-projects');
export const GEO_SOURCES_URL = getApiUrl('geo-sources');
export const GEO_RECOMMENDATIONS_URL = getApiUrl('geo-recommendations');
export const GEO_TRACKING_URL = getApiUrl('geo-tracking');
export const GEO_ADMIN_URL = getApiUrl('geo-admin');

const TOKEN_KEY = 'geo_token';
const PROJECT_KEY = 'geo_project_id';

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export const projectStore = {
  get: () => localStorage.getItem(PROJECT_KEY),
  set: (id: string) => localStorage.setItem(PROJECT_KEY, id),
  clear: () => localStorage.removeItem(PROJECT_KEY),
};

// Функции, к запросам которых НЕ нужно добавлять project_id (глобальные/межпроектные)
const PROJECT_AGNOSTIC = [GEO_AUTH_URL, GEO_PROJECTS_URL, GEO_SETTINGS_URL];

/** Добавляет project_id в URL (query) и в JSON-body, если он ещё не задан явно. */
function withProject(url: string, init: RequestInit): { url: string; init: RequestInit } {
  const projectId = projectStore.get();
  if (!projectId) return { url, init };
  if (PROJECT_AGNOSTIC.some((u) => u && url.startsWith(u))) return { url, init };

  let nextUrl = url;
  if (!/[?&]project_id=/.test(url)) {
    nextUrl += (url.includes('?') ? '&' : '?') + `project_id=${encodeURIComponent(projectId)}`;
  }

  let nextInit = init;
  const method = (init.method || 'GET').toUpperCase();
  if (method !== 'GET' && typeof init.body === 'string') {
    try {
      const parsed = JSON.parse(init.body);
      if (parsed && typeof parsed === 'object' && parsed.project_id == null) {
        parsed.project_id = projectId;
        nextInit = { ...init, body: JSON.stringify(parsed) };
      }
    } catch {
      /* тело не JSON — оставляем как есть */
    }
  }
  return { url: nextUrl, init: nextInit };
}

async function request<T>(url: string, init: RequestInit = {}): Promise<T> {
  const token = tokenStore.get();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) headers['X-Auth-Token'] = token;

  const withProj = withProject(url, init);
  url = withProj.url;
  init = withProj.init;

  let res: Response;
  try {
    res = await fetch(url, { ...init, headers });
  } catch (netErr) {
    throw new Error(
      'Не удалось связаться с сервером. Проверьте интернет-соединение и попробуйте ещё раз.',
    );
  }
  const text = await res.text();
  let data: { error?: string; message?: string } = {};
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { error: text.slice(0, 200) };
    }
  }
  if (!res.ok) {
    // Сервер передаёт message — приоритет ему (понятный пользователю текст)
    const msg = data.message || data.error || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data as T;
}

export type GeoUser = {
  id: string;
  email: string;
  tenant_id: string;
  company: string;
  plan?: string;
  is_owner: boolean;
};

export type GeoBrand = {
  id: string;
  name: string;
  aliases: string[];
  is_own: boolean;
  created_at: string;
};

export type GeoQueryCategory = 'commercial' | 'comparison' | 'informational' | 'branded' | 'navigational' | 'local' | 'other';
export type GeoQueryIntent = 'buy' | 'compare' | 'choose' | 'learn' | 'find' | 'review' | 'other';

export type GeoQueryMetrics = {
  own_mentions: number;
  competitor_mentions: number;
  total_mentions: number;
  sov: number;
  trend: '+' | '-' | '=';
  sov_delta: number;
  top_competitor: { name: string; count: number } | null;
  window_days: number;
};

export type GeoQuery = {
  id: string;
  text: string;
  language: string;
  is_active: boolean;
  category: GeoQueryCategory | null;
  intent: GeoQueryIntent | null;
  notes: string | null;
  source: string;
  created_at: string;
  last_polled: string | null;
  responses_count: number;
  metrics?: GeoQueryMetrics | null;
};

export type GeoQuerySuggestion = {
  text: string;
  category: GeoQueryCategory;
  intent: GeoQueryIntent;
  reason: string;
  mentions_own: boolean;
};

export type GeoCompetitorGap = {
  id: string;
  text: string;
  category: GeoQueryCategory | null;
  intent: GeoQueryIntent | null;
  responses: number;
  own_mentions: number;
  competitor_mentions: number;
  top_competitors: Array<{ name: string; count: number }>;
};

export const geoApi = {
  register: (email: string, password: string, company: string, referral_code?: string) =>
    request<{ token: string; user: GeoUser; bonus?: string }>(
      `${GEO_AUTH_URL}?action=register`,
      { method: 'POST', body: JSON.stringify({ email, password, company, referral_code }) },
    ),

  login: (email: string, password: string) =>
    request<{ token: string; user: GeoUser }>(`${GEO_AUTH_URL}?action=login`, {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<{ user: GeoUser }>(`${GEO_AUTH_URL}?action=me`, { method: 'GET' }),

  brands: {
    list: () => request<{ brands: GeoBrand[] }>(GEO_BRANDS_URL, { method: 'GET' }),
    create: (data: { name: string; aliases?: string[]; is_own?: boolean }) =>
      request<{ brand: GeoBrand }>(GEO_BRANDS_URL, { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Partial<{ name: string; aliases: string[]; is_own: boolean }>) =>
      request<{ ok: true }>(`${GEO_BRANDS_URL}?id=${id}`, { method: 'PUT', body: JSON.stringify(data) }),
    remove: (id: string) =>
      request<{ ok: true }>(`${GEO_BRANDS_URL}?id=${id}`, { method: 'DELETE' }),
  },

  queries: {
    list: (days = 14) =>
      request<{ queries: GeoQuery[] }>(`${GEO_QUERIES_URL}?days=${days}`, { method: 'GET' }),
    create: (data: {
      text: string;
      language?: string;
      is_active?: boolean;
      category?: GeoQueryCategory | null;
      intent?: GeoQueryIntent | null;
      notes?: string | null;
      source?: string;
    }) =>
      request<{ query: GeoQuery }>(GEO_QUERIES_URL, { method: 'POST', body: JSON.stringify(data) }),
    update: (
      id: string,
      data: Partial<{
        text: string;
        language: string;
        is_active: boolean;
        category: GeoQueryCategory | null;
        intent: GeoQueryIntent | null;
        notes: string | null;
      }>,
    ) =>
      request<{ ok: true }>(`${GEO_QUERIES_URL}?id=${id}`, { method: 'PUT', body: JSON.stringify(data) }),
    remove: (id: string) =>
      request<{ ok: true }>(`${GEO_QUERIES_URL}?id=${id}`, { method: 'DELETE' }),
    suggest: (data: {
      industry?: string;
      region?: string;
      count?: number;
      focus?: 'all' | 'commercial' | 'comparison' | 'informational' | 'branded';
      extra_context?: string;
    } = {}) =>
      request<{
        suggestions: GeoQuerySuggestion[];
        context: { own_brand: string | null; competitors_count: number; industry: string | null; region: string };
      }>(`${GEO_QUERIES_URL}?action=suggest`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    bulkCreate: (
      items: Array<string | {
        text: string;
        language?: string;
        category?: GeoQueryCategory | null;
        intent?: GeoQueryIntent | null;
        notes?: string | null;
        source?: string;
      }>,
    ) =>
      request<{ created: number; skipped: number; total: number }>(
        `${GEO_QUERIES_URL}?action=bulk_create`,
        { method: 'POST', body: JSON.stringify({ items }) },
      ),
    competitorGaps: (days = 14) =>
      request<{ gaps: GeoCompetitorGap[]; weak_spots: GeoCompetitorGap[]; window_days: number }>(
        `${GEO_QUERIES_URL}?action=competitor_gaps&days=${days}`,
        { method: 'GET' },
      ),
  },

  poll: (queryId?: string) =>
    request<GeoPollResponse>(GEO_POLL_URL, {
      method: 'POST',
      body: JSON.stringify(queryId ? { query_id: queryId } : {}),
    }),

  pollBatch: (params: { offset?: number; batch_size?: number; query_id?: string } = {}) =>
    request<GeoPollResponse>(GEO_POLL_URL, {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  /** Опросить все запросы пачками с автоматическим продолжением до конца. */
  pollAll: async (
    onProgress?: (info: { processed: number; total: number; responses: number; mentions: number }) => void,
  ): Promise<GeoPollResponse> => {
    let offset = 0;
    const totals = { polled: 0, responses: 0, mentions: 0, total: 0 };
    const allErrors: Array<{ query_id: string; provider: string; error: string }> = [];
    let lastNote: string | null | undefined = null;
    // Защита от бесконечного цикла. По 1 запросу за вызов (3 нейросети на запрос).
    for (let i = 0; i < 300; i++) {
      const r = await request<GeoPollResponse>(GEO_POLL_URL, {
        method: 'POST',
        body: JSON.stringify({ offset, batch_size: 1 }),
      });
      totals.polled += r.polled;
      totals.responses += r.responses;
      totals.mentions += r.mentions;
      totals.total = r.total ?? totals.total;
      if (r.errors) allErrors.push(...r.errors);
      if (r.note) lastNote = r.note;
      onProgress?.({
        processed: Math.min(offset + (r.processed_in_batch ?? 0), totals.total || 0),
        total: totals.total,
        responses: totals.responses,
        mentions: totals.mentions,
      });
      // Если у поставщика реально закончились деньги — не дёргаем дальше
      if (r.note === 'billing_blocked') break;
      if (r.next_offset == null) break;
      offset = r.next_offset;
    }
    return {
      polled: totals.polled,
      responses: totals.responses,
      mentions: totals.mentions,
      total: totals.total,
      next_offset: null,
      note: lastNote ?? undefined,
      errors: allErrors.slice(0, 20),
    };
  },

  analytics: {
    overview: (days = 7) =>
      request<GeoOverview>(`${GEO_ANALYTICS_URL}?action=overview&days=${days}`, { method: 'GET' }),
    sovTrend: (days = 7) =>
      request<{ trend: Array<Record<string, number | string>>; brands: Array<{ id: string; name: string; is_own: boolean }> }>(
        `${GEO_ANALYTICS_URL}?action=sov_trend&days=${days}`,
        { method: 'GET' },
      ),
    mentions: (days = 7, limit = 20) =>
      request<{ mentions: GeoMention[] }>(
        `${GEO_ANALYTICS_URL}?action=mentions&days=${days}&limit=${limit}`,
        { method: 'GET' },
      ),
    coverage: (days = 7) =>
      request<{ coverage: GeoCoverageRow[] }>(`${GEO_ANALYTICS_URL}?action=coverage&days=${days}`, { method: 'GET' }),
    pubCheckStats: () =>
      request<GeoPubCheckStats>(`${GEO_ANALYTICS_URL}?action=pub_check_stats`, { method: 'GET' }),
  },

  content: {
    list: () => request<{ drafts: GeoDraftListItem[] }>(GEO_CONTENT_URL, { method: 'GET' }),
    get: (id: string) =>
      request<{ draft: GeoDraft }>(`${GEO_CONTENT_URL}?id=${id}`, { method: 'GET' }),
    generate: (data: { query_id?: string; topic?: string; tone?: string; length?: string; model?: string }) =>
      request<{ draft: GeoDraft }>(`${GEO_CONTENT_URL}?action=generate`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    create: (data: { title: string; content_md: string; query_id?: string | null; target_keywords?: string[]; status?: string; published_url?: string | null }) =>
      request<{ draft: GeoDraft & { publication_id?: string | null } }>(GEO_CONTENT_URL, {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    update: (id: string, data: Partial<{ title: string; content_md: string; status: string; target_keywords: string[]; published_url: string | null }>) =>
      request<{ ok: true; publication_id?: string | null; status?: string }>(
        `${GEO_CONTENT_URL}?id=${id}`,
        { method: 'PUT', body: JSON.stringify(data) },
      ),
    remove: (id: string) =>
      request<{ ok: true }>(`${GEO_CONTENT_URL}?id=${id}`, { method: 'DELETE' }),
  },

  publications: {
    list: () => request<{ publications: GeoPublication[] }>(GEO_PUBS_URL, { method: 'GET' }),
    create: (data: {
      title: string; url?: string; urls?: string[]; platform?: string; draft_id?: string;
      query_id?: string; published_at?: string; notes?: string; status?: string;
    }) => request<{ publication: GeoPublication }>(GEO_PUBS_URL, { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Partial<{ title: string; url: string; urls: string[]; platform: string; status: string; notes: string }>) =>
      request<{ ok: true }>(`${GEO_PUBS_URL}?id=${id}`, { method: 'PUT', body: JSON.stringify(data) }),
    remove: (id: string) =>
      request<{ ok: true }>(`${GEO_PUBS_URL}?id=${id}`, { method: 'DELETE' }),
    check: (id: string) =>
      request<{
        found: boolean;
        summary?: string;
        results: Array<{
          provider: string;
          found: boolean;
          snippet?: string;
          citations?: string[];
          matches?: string[];
          error?: string;
        }>;
      }>(`${GEO_PUBS_URL}?id=${id}&action=check`, { method: 'POST', body: '{}' }),
    history: (id: string) =>
      request<{ checks: Array<{ id: string; provider: string; found: boolean; snippet: string | null; checked_at: string }> }>(
        `${GEO_PUBS_URL}?id=${id}&action=checks`,
        { method: 'GET' },
      ),
  },

  auth: {
    changePassword: (data: { current_password: string; new_password: string; new_password_confirm: string }) =>
      request<{ ok: true }>(`${GEO_AUTH_URL}?action=change_password`, { method: 'POST', body: JSON.stringify(data) }),
  },

  settings: {
    get: () => request<{ settings: GeoSettings }>(GEO_SETTINGS_URL, { method: 'GET' }),
    update: (data: Partial<{
      poll_enabled: boolean; poll_interval_hours: number;
      pub_check_enabled: boolean; pub_check_interval_hours: number;
      company: string;
    }>) =>
      request<{ settings: GeoSettings }>(GEO_SETTINGS_URL, { method: 'PUT', body: JSON.stringify(data) }),
    runs: (limit = 20) =>
      request<{ runs: GeoScheduleRun[] }>(`${GEO_SETTINGS_URL}?action=runs&limit=${limit}`, { method: 'GET' }),
    runNow: (kind: 'poll' | 'pub_check' | 'all' = 'all') =>
      request<{ ok: true; kind: string; cron_triggered: boolean; message: string }>(
        `${GEO_SETTINGS_URL}?action=run_now`,
        { method: 'POST', body: JSON.stringify({ kind }) },
      ),
  },

  sources: {
    list: (days = 30, limit = 20) =>
      request<{ sources: GeoSourcesRow[]; total: number }>(`${GEO_SOURCES_URL}?days=${days}&limit=${limit}`, { method: 'GET' }),
  },

  recommendations: {
    list: () =>
      request<{ recommendations: GeoRecommendation[]; summary: { open: number; done: number; dismissed: number }; by_category: Record<string, number> }>(
        `${GEO_RECOMMENDATIONS_URL}?action=list`,
        { method: 'GET' },
      ),
    update: (id: string, status: string) =>
      request<{ ok: true }>(`${GEO_RECOMMENDATIONS_URL}?id=${id}`, {
        method: 'PUT',
        body: JSON.stringify({ status }),
      }),
    generate: () =>
      request<{ generated: number }>(`${GEO_RECOMMENDATIONS_URL}?action=generate`, {
        method: 'POST',
        body: '{}',
      }),
    analyze: () =>
      request<{ report: GeoAnalysisReport }>(`${GEO_RECOMMENDATIONS_URL}?action=analyze`, {
        method: 'GET',
      }),
  },

  projects: {
    list: () => request<{ projects: GeoProject[] }>(GEO_PROJECTS_URL, { method: 'GET' }),
    create: (data: { name: string; description?: string }) =>
      request<{ project: GeoProject }>(GEO_PROJECTS_URL, { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Partial<{ name: string; description: string }>) =>
      request<{ ok: true }>(`${GEO_PROJECTS_URL}?id=${id}`, { method: 'PUT', body: JSON.stringify(data) }),
    remove: (id: string) =>
      request<{ ok: true }>(`${GEO_PROJECTS_URL}?id=${id}`, { method: 'DELETE' }),
  },

  tracking: {
    list: (limit = 50) =>
      request<{ results: GeoTrackingResult[] }>(`${GEO_TRACKING_URL}?limit=${limit}`, { method: 'GET' }),
    run: () =>
      request<{ checked: number; mentioned: number; results?: GeoTrackingResult[] }>(GEO_TRACKING_URL, {
        method: 'POST',
        body: '{}',
      }),
  },

  plans: {
    info: () =>
      request<{ plan: GeoPlanDetail; usage: GeoPlanUsage; referral: { code: string; referred_by: string | null; active_referrals: number } }>(
        `${GEO_ADMIN_URL}?action=plan_info`, { method: 'GET' }
      ),
    list: () =>
      request<{ plans: Record<string, GeoPlanSummary> }>(
        `${GEO_SETTINGS_URL}?action=plan`, { method: 'GET' }
      ),
  },

  referral: {
    stats: () =>
      request<GeoReferralStats>(`${GEO_ADMIN_URL}?action=referral_stats`, { method: 'GET' }),
    list: () =>
      request<{ referrals: GeoReferralRow[] }>(`${GEO_ADMIN_URL}?action=referral_list`, { method: 'GET' }),
    payouts: () =>
      request<{ payouts: GeoPayoutRow[] }>(`${GEO_ADMIN_URL}?action=payout_list`, { method: 'GET' }),
    requestPayout: () =>
      request<{ payout: GeoPayoutRow }>(`${GEO_ADMIN_URL}?action=request_payout`, { method: 'POST' }),
  },
};

export type GeoProject = {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  own_brand: string | null;
  brands_count: number;
  queries_count: number;
  created_at: string;
};

export type GeoPollResponse = {
  polled: number;
  responses: number;
  mentions: number;
  total?: number;
  processed_in_batch?: number;
  next_offset: number | null;
  note?: string;
  errors?: Array<{ query_id: string; provider: string; error: string }>;
};

export type GeoSettings = {
  company: string;
  plan: string;
  plan_label: string;
  poll_enabled: boolean;
  poll_interval_hours: number;
  pub_check_enabled: boolean;
  pub_check_interval_hours: number;
  last_auto_poll_at: string | null;
  last_auto_pub_check_at: string | null;
  poll_llm_model: string;
  available_models: Array<{ id: string; label: string; provider: string }>;
  polls_this_month: number;
  plan_limits: GeoPlanLimits;
};

export type GeoPlanLimits = {
  polls_per_month: number;
  queries_per_poll: number;
  projects: number;
  min_interval_hours: number;
  history_days: number;
  team_members: number;
  reports: boolean;
  reports_per_month: number;
  api_access: boolean;
};

export type GeoPlanDetail = {
  id: string;
  label: string;
  price_monthly: number;
  price_yearly: number;
  projects: number;
  queries_per_poll: number;
  polls_per_month: number;
  min_interval_hours: number;
  brands_per_project: number;
  regions: number;
  sources: number;
  history_days: number;
  team_members: number;
  allowed_models: string[] | null;
  reports: boolean;
  reports_per_month: number;
  api_access: boolean;
  white_label: boolean;
  support: string;
  referral_commission: number;
};

export type GeoPlanSummary = {
  id: string;
  label: string;
  price_monthly: number;
  price_yearly: number;
  projects: number;
  queries_per_poll: number;
  polls_per_month: number;
  min_interval_hours: number;
  brands_per_project: number;
  regions: number;
  history_days: number;
  reports: boolean;
  api_access: boolean;
  support: string;
};

export type GeoPlanUsage = {
  polls_this_month: number;
};

export type GeoReferralStats = {
  total_referrals: number;
  active_referrals: number;
  total_earnings: number;
  current_balance: number;
  total_paid_out: number;
};

export type GeoReferralRow = {
  id: string;
  status: string;
  lifetime_earnings: number;
  commission_rate: number;
  created_at: string;
  referred_company: string;
  referred_plan: string;
};

export type GeoPayoutRow = {
  id: string;
  period_start: string;
  period_end: string;
  amount: number;
  status: string;
  paid_at: string | null;
  created_at: string;
};

export type GeoScheduleRun = {
  id: string;
  kind: 'poll' | 'pub_check';
  status: 'ok' | 'error' | 'running';
  polled: number;
  responses: number;
  mentions: number;
  checked: number;
  found: number;
  error: string | null;
  started_at: string;
  finished_at: string | null;
};

export type GeoProviderResult = {
  found: boolean;
  checked_at: string | null;
};

export type GeoPublication = {
  id: string;
  title: string;
  url: string;
  urls: string[];
  extra_urls: string[];
  platform: string | null;
  status: string;
  notes: string | null;
  draft_id: string | null;
  query_id: string | null;
  query_text: string | null;
  published_at: string | null;
  last_check_at: string | null;
  last_check_found: boolean | null;
  created_at: string;
  updated_at: string;
  providers?: Record<string, GeoProviderResult>;
};

export type GeoDraftListItem = {
  id: string;
  title: string;
  status: string;
  word_count: number;
  target_keywords: string[];
  model: string | null;
  query_id: string | null;
  query_text: string | null;
  published_url: string | null;
  published_at: string | null;
  publication_id: string | null;
  created_at: string;
  updated_at: string;
};

export type GeoDraft = GeoDraftListItem & {
  content_md: string;
};

export type GeoOverview = {
  period_days: number;
  queries: { active: number; total: number };
  brands: { own: number; total: number };
  responses: number;
  mentions: number;
  mention_rate: number;
  responses_with_mention: number;
  competitors_count: number;
  own_sov: number;
  covered_queries: number;
  sov: Array<{
    brand_id: string;
    name: string;
    is_own: boolean;
    mentions: number;
    sov: number;
    avg_sentiment: number;
  }>;
};

export type GeoMention = {
  id: string;
  brand_name: string;
  is_own: boolean;
  sentiment: 'positive' | 'negative' | 'neutral';
  sentiment_score: number;
  snippet: string;
  position: number;
  provider: string;
  model: string;
  query_text: string;
  query_id: string;
  response_text?: string;
  created_at: string;
};

export type GeoCoverageRow = {
  query_id: string;
  text: string;
  language: string;
  responses: number;
  own_mentions: number;
  competitor_mentions: number;
  last_polled: string | null;
};

export type GeoSourcesRow = {
  id: string;
  url: string;
  domain: string;
  title: string | null;
  provider: string;
  position: number;
};

export type GeoRecommendation = {
  id: string;
  category: string;
  severity: string;
  title: string;
  description: string;
  impact: string;
  effort: string;
  metric_name: string | null;
  metric_current: number | null;
  metric_target: number | null;
  status: string;
  action_url: string | null;
  created_at: string;
  updated_at: string;
};

export type GeoStalePublication = {
  id: string;
  title: string;
  published_at: string | null;
  age_days: number;
  freshness_score: number;
};

export type GeoPubCheckStats = {
  freshness: { total: number; avg_score: number; good_count: number; stale_count: number };
  check_stats: Record<string, { total: number; found: number; found_rate: number }>;
  sentiment: { total: number; positive: number; negative: number; neutral: number; avg_score: number };
  stale_publications: GeoStalePublication[];
};

export type GeoAnalysisReport = {
  generated_at: string;
  brands: { total: number; own: number; competitors: number };
  queries: { total: number; informational: number; commercial: number; info_pct: number };
  sov: {
    own_sov_pct: number;
    total_mentions: number;
    own_mentions: number;
    brands: Record<string, { name: string; is_own: boolean; mentions: number; sov_pct: number }>;
  };
  sentiment: {
    avg_score: number;
    distribution: Record<string, number>;
    positive_pct: number;
    negative_pct: number;
    neutral_pct: number;
  };
  coverage: { covered_queries: number; total_queries: number; coverage_pct: number };
  sources: { total: number; recent_week: number; top_domains: { domain: string; count: number }[] };
  publications: { total: number; published_last_month: number; avg_freshness: number; fresh_ok_count: number };
  content: { total_drafts: number; published: number };
  reddit: { total: number; recent_week: number };
  platforms: { youtube: number; g2: number };
  api_keys: { reddit_configured: boolean; youtube_configured: boolean };
};

export type GeoTrackingResult = {
  id: string;
  brand_name: string;
  ai_platform: string;
  query_text: string;
  mentioned: boolean;
  sentiment: string | null;
  snippet: string | null;
  position: number | null;
  response_text: string;
  created_at: string;
};