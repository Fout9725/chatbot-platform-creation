"""Inline keyboard builders for Neurophoto bot."""
from neuro_config import MODELS, PACKAGES, ASPECT_RATIOS, STYLE_PRESETS, DEFAULT_MODEL

# VK inline keyboard limits enforced by _vk_convert_keyboard:
# max 6 rows; per-row limit depends on total rows.
# For 5 rows: max 2 per row = 10 total.
# We use 6 models/page (3 rows × 2) + 1 nav row + 1 restart = 5 rows.
_VK_ITEMS_PER_PAGE = 6


def _vk_paginated(items, callback_prefix, page=0, include_home=True):
    """Build paginated keyboard within VK limits when platform is VK."""
    total = len(items)
    start = page * _VK_ITEMS_PER_PAGE
    end = min(start + _VK_ITEMS_PER_PAGE, total)

    buttons = []
    row = []
    for key, info in items[start:end]:
        icon = info.get('icon', '🤖')
        row.append({'text': f'{icon} {info["name"]}', 'callback_data': f'{callback_prefix}:{key}'})
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    # Navigation row (max 2 buttons for 5-row limit)
    nav = []
    if page > 0:
        nav.append({'text': '⬅️', 'callback_data': f'{callback_prefix}_page:{page-1}'})
    if include_home:
        nav.append({'text': '🏠', 'callback_data': 'go_start'})
    if end < total and len(nav) < 2:
        nav.append({'text': '➡️', 'callback_data': f'{callback_prefix}_page:{page+1}'})
    if nav:
        buttons.append(nav)
    # If nav is full but there's a next page, add it as separate row
    if end < total and page > 0 and len(nav) == 2:
        buttons.append([{'text': '➡️', 'callback_data': f'{callback_prefix}_page:{page+1}'}])

    return {'inline_keyboard': buttons}


def start_keyboard(has_last_result=False, show_admin=False):
    buttons = []
    if has_last_result:
        buttons.append([{'text': '🖼 Последний результат', 'callback_data': 'last_result'}])
    buttons.append([{'text': '📖 Инструкция по моделям', 'callback_data': 'show_info'}])
    buttons.append([{'text': '✨ Составить промпт (AI)', 'callback_data': 'show_prompt'}])
    buttons.append([{'text': '💎 Стили', 'callback_data': 'show_styles'}])
    buttons.append([{'text': '🖼 Галерея', 'callback_data': 'show_gallery'}])
    buttons.append([{'text': '💰 Тарифы и стоимость', 'callback_data': 'show_pricing'}])
    buttons.append([{'text': '💳 Пополнить баланс', 'callback_data': 'show_buy'}])
    if show_admin:
        buttons.append([{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}])
    return {'inline_keyboard': buttons}


def model_keyboard(page=0):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return _vk_paginated(list(MODELS.items()), 'model', page=page, include_home=True)
    buttons = []
    row = []
    for key, info in MODELS.items():
        icon = info.get('icon', '🤖')
        row.append({'text': f'{icon} {info["name"]}', 'callback_data': f'model:{key}'})
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return {'inline_keyboard': buttons}


def text_model_keyboard():
    from platform_context import get_platform
    if get_platform() == 'vk':
        text_models = [(k, v) for k, v in MODELS.items() if v.get('mode', '') in ('text2img', 'both')]
        return _vk_paginated(text_models, 'model', page=0, include_home=True)
    buttons = []
    row = []
    for key, info in MODELS.items():
        if info.get('mode', '') in ('text2img', 'both'):
            icon = info.get('icon', '🤖')
            row.append({'text': f'{icon} {info["name"]}', 'callback_data': f'model:{key}'})
            if len(row) == 2:
                buttons.append(row)
                row = []
    if row:
        buttons.append(row)
    buttons.append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def img_model_keyboard(multi_only=False):
    buttons = []
    row = []
    for key, info in MODELS.items():
        mode = info.get('mode', '')
        if mode in ('img2img', 'both'):
            if multi_only and not info.get('multi_photo'):
                continue
            icon = info.get('icon', '🤖')
            row.append({'text': f'{icon} {info["name"]}', 'callback_data': f'model:{key}'})
            if len(row) == 2:
                buttons.append(row)
                row = []
    if row:
        buttons.append(row)
    buttons.append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def info_keyboard(page=0):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return _vk_paginated(list(MODELS.items()), 'info', page=page, include_home=True)
    buttons = []
    row = []
    for key, info in MODELS.items():
        icon = info.get('icon', '🤖')
        row.append({'text': f'{icon} {info["name"]}', 'callback_data': f'info:{key}'})
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def prompt_keyboard(page=0):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return _vk_paginated(list(MODELS.items()), 'promptfor', page=page, include_home=True)
    buttons = []
    row = []
    for key, info in MODELS.items():
        icon = info.get('icon', '🤖')
        row.append({'text': f'{icon} {info["name"]}', 'callback_data': f'promptfor:{key}'})
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def ratio_keyboard(callback_prefix='ratio'):
    buttons = []
    for key, info in ASPECT_RATIOS.items():
        buttons.append([{'text': f'{info["icon"]} {info["label"]}', 'callback_data': f'{callback_prefix}:{key}'}])
    buttons.append([{'text': '🏠 Отмена', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def buy_keyboard():
    buttons = []
    for key, pkg in PACKAGES.items():
        buttons.append([{'text': f"💳 {pkg['label']}", 'callback_data': f'buy:{key}'}])
    buttons.append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def after_gen_keyboard():
    return {'inline_keyboard': [
        [{'text': '✏️ Редактировать', 'callback_data': 'after_edit'},
         {'text': '🎨 Сменить дизайн', 'callback_data': 'after_redesign'}],
        [{'text': '🔄 Вариации', 'callback_data': 'after_variations'},
         {'text': '🔍 Upscale', 'callback_data': 'after_upscale'}],
        [{'text': '🎨 Стили', 'callback_data': 'show_styles'},
         {'text': '🏠 На главную', 'callback_data': 'go_start'}]
    ]}


def style_presets_keyboard(model_key=None):
    buttons = []
    for key, preset in STYLE_PRESETS.items():
        if model_key and model_key not in preset.get('models', []):
            continue
        buttons.append([{
            'text': f"{preset['icon']} {preset['name']}",
            'callback_data': f'style:{key}'
        }])
    buttons.append([{'text': '🏠 Отмена', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def upscale_keyboard():
    from neuro_config import MODELS
    buttons = []
    for key, info in MODELS.items():
        if info.get('supports_upscale') and info.get('mode') in ('img2img', 'both'):
            icon = info.get('icon', '🤖')
            buttons.append([{'text': f"🔍 {icon} {info['name']}", 'callback_data': f'upscale:{key}'}])
    if not buttons:
        buttons.append([{'text': '❌ Нет моделей для upscale', 'callback_data': 'go_start'}])
    buttons.append([{'text': '🏠 Отмена', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def inpaint_keyboard():
    from neuro_config import MODELS
    buttons = []
    for key, info in MODELS.items():
        if info.get('supports_inpaint') and info.get('mode') in ('img2img', 'both'):
            icon = info.get('icon', '🤖')
            buttons.append([{'text': f"🖌 {icon} {info['name']}", 'callback_data': f'inpaint:{key}'}])
    if not buttons:
        buttons.append([{'text': '❌ Нет моделей для inpainting', 'callback_data': 'go_start'}])
    buttons.append([{'text': '🏠 Отмена', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}


def admin_keyboard():
    return {'inline_keyboard': [
        [{'text': '📊 Статистика', 'callback_data': 'admin_stats'}],
        [{'text': '👥 Список пользователей', 'callback_data': 'admin_users'}],
        [{'text': '➕ Выдать генерации', 'callback_data': 'admin_grant'}],
        [{'text': '➖ Списать генерации', 'callback_data': 'admin_revoke'}],
        [{'text': '📢 Рассылка всем', 'callback_data': 'admin_broadcast'}],
        [{'text': '🏠 На главную', 'callback_data': 'go_start'}],
    ]}


def gallery_keyboard(page=0, total_pages=1):
    buttons = []
    nav_row = []
    if page > 0:
        nav_row.append({'text': '⬅️ Назад', 'callback_data': f'gallery_page:{page-1}'})
    nav_row.append({'text': f'{page+1}/{total_pages}', 'callback_data': 'gallery_info'})
    if page < total_pages - 1:
        nav_row.append({'text': '➡️ Вперёд', 'callback_data': f'gallery_page:{page+1}'})
    if nav_row:
        buttons.append(nav_row)
    buttons.append([{'text': '🏠 Главное меню', 'callback_data': 'go_start'}])
    return {'inline_keyboard': buttons}
