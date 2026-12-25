import json
import os
import logging
import psycopg2
from datetime import datetime

from tg import send_msg, call

DATABASE_URL = os.environ.get('DATABASE_URL', '')
VSEGPT_API_KEY = os.environ.get('VSEGPT_API_KEY', '')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

WELCOME_TEXT = (
    "👋 Привет! Я бот-менеджер закупок.\n\n"
    "Я помогаю создавать и управлять тендерами, "
    "находить поставщиков и анализировать предложения.\n\n"
    "Команды:\n"
    "/start — Начать\n"
    "/help — Помощь"
)

HELP_TEXT = (
    "🤖 Бот-менеджер закупок\n\n"
    "Команды:\n"
    "/start — Перезапустить\n"
    "/help — Эта справка\n\n"
    "Просто напишите мне сообщение о вашей потребности в закупке, "
    "и я помогу оформить тендер."
)

def handler(event, context):
    method = event.get('httpMethod', 'GET')

    if method == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type'},
            'body': ''
        }

    if method == 'GET':
        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'},
            'body': json.dumps({'status': 'ok', 'bot': 'procurement-bot'}),
        }

    try:
        body = json.loads(event.get('body', '{}'))
    except Exception:
        return {'statusCode': 200, 'headers': {'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'}, 'body': json.dumps({'status': 'ok'})}

    if not body:
        return {'statusCode': 200, 'headers': {'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'}, 'body': json.dumps({'status': 'ok'})}

    try:
        if 'message' in body:
            msg = body['message']
            chat_id = msg['chat']['id']
            user_id = msg['from']['id']
            text = msg.get('text', '')

            if text == '/start':
                send_msg(chat_id, WELCOME_TEXT)
            elif text == '/help':
                send_msg(chat_id, HELP_TEXT)
            else:
                send_msg(chat_id, f"Спасибо! Ваше сообщение получено. Скоро с вами свяжется менеджер.")

    except Exception as e:
        logger.error(f"Error processing update: {e}", exc_info=True)

    return {'statusCode': 200, 'headers': {'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'}, 'body': json.dumps({'status': 'ok'})}
