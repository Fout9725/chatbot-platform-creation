"""
Business: GEO Report — генерация PDF/HTML отчёта по данным GEO-платформы.
Args: event с httpMethod=GET, headers (X-Auth-Token), queryStringParameters (format=html|json, days)
Returns: HTML/JOSN отчёт
"""
import json
import os
import re
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
from geo_common import get_db, get_tenant, cors_headers


def cors_headers_html():
    h = cors_headers()
    h['Content-Type'] = 'text/html; charset=utf-8'
    return h


def resp(status, body, html=False):
    return {'statusCode': status, 'headers': cors_headers_html() if html else cors_headers(),
            'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str) if not html else body}


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}

    headers = event.get('headers') or {}
    tenant_id = get_tenant(headers)
    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    qs = event.get('queryStringParameters') or {}
    fmt = (qs.get('format') or 'html').strip().lower()
    try:
        days = max(1, min(365, int(qs.get('days', '30'))))
    except (TypeError, ValueError):
        days = 30

    report = build_report(tenant_id, days)

    if fmt == 'json':
        return resp(200, report)
    return resp(200, render_html(report), html=True)


def build_report(tenant_id, days):
    conn = get_db()
    data = {
        'generated_at': datetime.utcnow().isoformat(),
        'period_days': days,
        'company': '',
        'overview': {},
        'sov_trend': [],
        'mentions': [],
        'coverage': [],
        'recommendations': [],
        'hall_of_fame': [],
        'penalty_box': [],
        'sources': [],
        'platforms': {},
    }
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT name FROM geo_tenants WHERE id = %s', (tenant_id,))
            tenant = cur.fetchone()
            data['company'] = tenant['name'] if tenant else 'Company'

            cur.execute(
                "SELECT COUNT(*) FILTER (WHERE is_active) AS active, COUNT(*) AS total "
                "FROM geo_tracked_queries WHERE tenant_id = %s", (tenant_id,)
            )
            data['overview']['queries'] = dict(cur.fetchone())

            cur.execute(
                "SELECT COUNT(*) FILTER (WHERE is_own) AS own, COUNT(*) AS total "
                "FROM geo_brands WHERE tenant_id = %s", (tenant_id,)
            )
            data['overview']['brands'] = dict(cur.fetchone())

            cur.execute(
                "SELECT r.polled_at::date AS day, COUNT(*) AS cnt "
                "FROM geo_llm_responses r "
                "WHERE r.tenant_id = %s AND r.polled_at >= NOW() - (%s || ' days')::interval "
                "GROUP BY 1 ORDER BY 1",
                (tenant_id, days)
            )
            data['overview']['poll_history'] = [dict(r) for r in cur.fetchall()]

            cur.execute(
                "SELECT b.name, b.is_own, COUNT(m.id) AS mentions "
                "FROM geo_brands b LEFT JOIN geo_mentions m ON m.brand_id = b.id AND m.tenant_id = b.tenant_id "
                "AND m.created_at >= NOW() - (%s || ' days')::interval "
                "WHERE b.tenant_id = %s GROUP BY b.id, b.name, b.is_own ORDER BY mentions DESC",
                (days, tenant_id)
            )
            brand_rows = cur.fetchall()
            total_mentions = sum(r['mentions'] for r in brand_rows) or 0
            data['overview']['sov'] = [{
                'name': r['name'], 'is_own': r['is_own'],
                'mentions': r['mentions'],
                'sov': round((r['mentions'] / total_mentions * 100) if total_mentions else 0, 1),
            } for r in brand_rows]
            data['overview']['own_sov'] = next(
                (b['sov'] for b in data['overview']['sov'] if b['is_own']), 0
            )

            cur.execute(
                "SELECT m.id, m.sentiment, m.snippet, m.created_at, b.name AS brand_name, "
                "q.text AS query_text "
                "FROM geo_mentions m "
                "JOIN geo_brands b ON b.id = m.brand_id "
                "JOIN geo_llm_responses r ON r.id = m.response_id "
                "JOIN geo_tracked_queries q ON q.id = r.query_id "
                "WHERE m.tenant_id = %s AND m.created_at >= NOW() - (%s || ' days')::interval "
                "ORDER BY m.created_at DESC LIMIT 50",
                (tenant_id, days)
            )
            data['mentions'] = [{
                'id': str(r['id']), 'brand_name': r['brand_name'],
                'sentiment': r['sentiment'], 'snippet': r['snippet'][:200],
                'query_text': r['query_text'],
                'created_at': r['created_at'].isoformat(),
            } for r in cur.fetchall()]

            cur.execute(
                "SELECT id, title, url, status, last_check_found, schema_score, freshness_score, created_at "
                "FROM geo_publications_v2 WHERE tenant_id = %s ORDER BY created_at DESC LIMIT 20",
                (tenant_id,)
            )
            data['publications'] = [dict(r) for r in cur.fetchall()]

            cur.execute(
                "SELECT id, title, severity, status, category FROM geo_recommendations "
                "WHERE tenant_id = %s ORDER BY created_at DESC LIMIT 20",
                (tenant_id,)
            )
            data['recommendations'] = [dict(r) for r in cur.fetchall()]

            cur.execute(
                "SELECT id, title, entry_type, reason, metric_value, week_start "
                "FROM geo_content_hall_of_fame "
                "WHERE tenant_id = %s ORDER BY week_start DESC LIMIT 10",
                (tenant_id,)
            )
            hof = cur.fetchall()
            data['hall_of_fame'] = [r for r in hof if r['entry_type'] == 'hall_of_fame']
            data['penalty_box'] = [r for r in hof if r['entry_type'] == 'penalty_box']

            cur.execute(
                "SELECT rs.url, rs.domain, rs.title, rs.position, r.provider "
                "FROM geo_response_sources rs "
                "JOIN geo_llm_responses r ON r.id = rs.response_id "
                "WHERE rs.tenant_id = %s AND r.polled_at >= NOW() - (%s || ' days')::interval "
                "ORDER BY rs.created_at DESC LIMIT 30",
                (tenant_id, days)
            )
            data['sources'] = [dict(r) for r in cur.fetchall()]

            cur.execute(
                "SELECT platform, COUNT(*) AS count FROM geo_platform_mentions "
                "WHERE tenant_id = %s GROUP BY platform",
                (tenant_id,)
            )
            for r in cur.fetchall():
                data['platforms'][r['platform']] = {'count': r['count']}

    finally:
        conn.close()

    pos = sum(1 for m in data['mentions'] if m['sentiment'] == 'positive')
    neg = sum(1 for m in data['mentions'] if m['sentiment'] == 'negative')
    total_m = len(data['mentions'])
    data['overview']['sentiment'] = {
        'positive': pos, 'negative': neg, 'neutral': total_m - pos - neg, 'total': total_m,
    }

    return data


def render_html(data):
    esc = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;') if s else ''

    sov_rows = ''.join(
        f'<tr><td>{esc(b["name"])}</td><td>{b["is_own"] and "⭐" or ""}</td>'
        f'<td>{b["mentions"]}</td><td>{b["sov"]}%</td></tr>'
        for b in data.get('overview', {}).get('sov', [])
    )

    ment_rows = ''.join(
        f'<tr><td>{esc(m["brand_name"])}</td>'
        f'<td><span class="sent-{m["sentiment"]}">{m["sentiment"]}</span></td>'
        f'<td>{esc(m["snippet"][:150])}...</td>'
        f'<td>{esc(m["created_at"][:10])}</td></tr>'
        for m in data.get('mentions', [])[:20]
    )

    poll_days = ''.join(
        f'<div class="poll-bar" style="height:{max(3, min(60, p["cnt"] * 3))}px" '
        f'title="{esc(p["day"])}: {p["cnt"]} responses"></div>'
        for p in data.get('overview', {}).get('poll_history', [])
    )

    o = data.get('overview', {})
    s = o.get('sentiment', {})
    sen = f'<div class="sentiment-bars">' \
          f'<div class="bar pos" style="width:{s.get("positive", 0) / max(1, s.get("total", 1)) * 100}%">{s.get("positive", 0)}</div>' \
          f'<div class="bar neu" style="width:{s.get("neutral", 0) / max(1, s.get("total", 1)) * 100}%">{s.get("neutral", 0)}</div>' \
          f'<div class="bar neg" style="width:{s.get("negative", 0) / max(1, s.get("total", 1)) * 100}%">{s.get("negative", 0)}</div>' \
          f'</div>' if s.get('total', 0) > 0 else '<p>No sentiment data</p>'

    hof_rows = ''.join(
        f'<tr><td>{esc(h["title"])}</td><td>{esc(h["reason"])}</td>'
        f'<td>{h.get("metric_value", 0)}</td></tr>'
        for h in data.get('hall_of_fame', [])
    ) or '<tr><td colspan="3">No entries yet</td></tr>'

    pen_rows = ''.join(
        f'<tr><td>{esc(h["title"])}</td><td>{esc(h["reason"])}</td>'
        f'<td>{h.get("metric_value", 0)}</td></tr>'
        for h in data.get('penalty_box', [])
    ) or '<tr><td colspan="3">No entries yet</td></tr>'

    src_rows = ''.join(
        f'<tr><td>{esc(s["domain"])}</td><td>{esc(s["title"][:60])}</td>'
        f'<td>{esc(s.get("provider", ""))}</td></tr>'
        for s in data.get('sources', [])[:15]
    ) or '<tr><td colspan="3">No sources yet</td></tr>'

    rec_items = ''.join(
        f'<div class="rec {"sev-" + str(r.get("severity", "medium"))}">'
        f'<strong>{esc(r["title"])}</strong> — {esc(r.get("status", ""))}</div>'
        for r in data.get('recommendations', [])[:10]
    ) or '<p>No recommendations yet</p>'

    return f'''<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>GEO Report — {esc(data.get("company", ""))}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f8fafc;color:#1e293b;padding:20px}}
h1{{font-size:24px;font-weight:700;margin-bottom:4px}}
.subtitle{{color:#64748b;font-size:14px;margin-bottom:24px}}
.section{{background:#fff;border-radius:12px;padding:20px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.section h2{{font-size:16px;font-weight:600;margin-bottom:12px;color:#334155;border-bottom:1px solid #e2e8f0;padding-bottom:8px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:16px}}
.card{{background:#f1f5f9;border-radius:8px;padding:14px}}
.card .val{{font-size:28px;font-weight:700;color:#0f172a}}
.card .lab{{font-size:12px;color:#64748b;margin-top:2px}}
.poll-chart{{display:flex;align-items:flex-end;gap:2px;height:64px;padding:4px 0}}
.poll-bar{{background:#6366f1;border-radius:2px;min-width:4px;flex:1}}
.sentiment-bars{{display:flex;height:24px;border-radius:6px;overflow:hidden;font-size:11px;font-weight:600;color:#fff;text-align:center}}
.sentiment-bars .bar{{line-height:24px}}
.pos{{background:#10b981}} .neu{{background:#94a3b8}} .neg{{background:#ef4444}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid #e2e8f0}}
th{{font-weight:600;color:#475569}}
.sent-positive{{color:#10b981}} .sent-negative{{color:#ef4444}} .sent-neutral{{color:#94a3b8}}
.rec{{padding:8px 12px;margin-bottom:6px;border-radius:6px;font-size:13px}}
.sev-high{{background:#fef2f2;border-left:3px solid #ef4444}}
.sev-medium{{background:#fffbeb;border-left:3px solid #f59e0b}}
.sev-low{{background:#f1f5f9;border-left:3px solid #94a3b8}}
.footer{{text-align:center;color:#94a3b8;font-size:11px;padding:16px}}
</style></head><body>
<h1>{esc(data.get("company", ""))} — GEO Report</h1>
<div class="subtitle">Period: last {data.get("period_days", 30)} days · Generated: {esc(data.get("generated_at", "")[:10])}</div>

<div class="cards">
<div class="card"><div class="val">{o.get("own_sov", 0)}%</div><div class="lab">SOV (Share of Voice)</div></div>
<div class="card"><div class="val">{len(data.get("mentions", []))}</div><div class="lab">Mentions in period</div></div>
<div class="card"><div class="val">{o.get("queries", {}).get("active", 0)}</div><div class="lab">Active queries</div></div>
<div class="card"><div class="val">{o.get("brands", {}).get("total", 0)}</div><div class="lab">Tracked brands</div></div>
</div>

<div class="section"><h2>Polling activity (last {data.get("period_days", 30)} days)</h2>
<div class="poll-chart">{poll_days}</div></div>

<div class="section"><h2>Sentiment distribution</h2>{sen}</div>

<div class="section"><h2>SOV by brand</h2>
<table><thead><tr><th>Brand</th><th></th><th>Mentions</th><th>SOV</th></tr></thead>
<tbody>{sov_rows}</tbody></table></div>

<div class="section"><h2>Latest mentions</h2>
<table><thead><tr><th>Brand</th><th>Sentiment</th><th>Snippet</th><th>Date</th></tr></thead>
<tbody>{ment_rows}</tbody></table></div>

<div class="section"><h2>AI citation sources (top domains)</h2>
<table><thead><tr><th>Domain</th><th>Title</th><th>Provider</th></tr></thead>
<tbody>{src_rows}</tbody></table></div>

<div class="section"><h2>Hall of Fame 🏆</h2>
<table><thead><tr><th>Content</th><th>Reason</th><th>Score</th></tr></thead>
<tbody>{hof_rows}</tbody></table></div>

<div class="section"><h2>Penalty Box ⚠️</h2>
<table><thead><tr><th>Content</th><th>Reason</th><th>Score</th></tr></thead>
<tbody>{pen_rows}</tbody></table></div>

<div class="section"><h2>Recommendations</h2>{rec_items}</div>

<div class="footer">Generated automatically by GEO Factory · intellect-pro.online</div>
</body></html>'''
