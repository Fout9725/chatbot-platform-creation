import json
import os
import urllib.request

BOT_TOKEN = os.environ.get('EXPERT_BOT_TOKEN', '')
WEBHOOK_URL = "https://48322b13-fb1c-4217-8ebb-e4d54e0c9fff.cfargotunnel.com/api/expert-unpacker-bot"


def handler(event, context):
    """Устанавливает Telegram webhook для бота-распаковщика эксперта"""
    if event.get('httpMethod') == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Max-Age': '86400'
            },
            'body': ''
        }

    headers = {'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'}

    params = event.get('queryStringParameters') or {}
    webhook_url = params.get('url', WEBHOOK_URL)

    if not BOT_TOKEN:
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({"error": "EXPERT_BOT_TOKEN not configured"})
        }

    tg_proxy = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
    api_url = f"{tg_proxy}/bot{BOT_TOKEN}/setWebhook"
    payload = json.dumps({"url": webhook_url}).encode('utf-8')
    _ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    req = urllib.request.Request(api_url, data=payload, headers={"Content-Type": "application/json", "User-Agent": _ua})

    try:
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read())
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({"telegram_response": result, "webhook_url": webhook_url})
            }
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({"error": str(e)})
        }
