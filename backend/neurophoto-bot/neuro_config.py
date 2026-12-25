"""Configuration, models, pricing, and constants for Neurophoto bot."""
import os
import re

# --- Security ---
SCHEMA = os.environ.get('MAIN_DB_SCHEMA', 'public')
if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', SCHEMA):
    raise ValueError(f'Invalid schema name: {SCHEMA}')

BOT_TOKEN = os.environ.get('NEUROPHOTO_BOT_TOKEN', '')
GEMINI_KEY = os.environ.get('GEMINI_API_KEY', '')
VSEGPT_KEY = os.environ.get('VSEGPT_API_KEY', '')
OPENROUTER_KEY = os.environ.get('OPENROUTER_API_KEY', '')
YOOKASSA_PAYMENT_URL = os.environ.get('YOOKASSA_PAYMENT_URL',
    'http://127.0.0.1:8000/api/yookassa-payment')

ADMIN_USER_IDS = {285675692}
VK_ADMIN_USER_IDS = {149207347}

# --- Limits ---
MAX_ALBUM_PHOTOS = 10
MAX_GENERATION_TIMEOUT = 120  # seconds
MAX_PHOTO_SIZE_MB = 20
MAX_PROMPT_LENGTH = 2000

# --- Models ---
MODELS = {
    'nano-banana': {
        'name': 'Nano Banana Pro Edit',
        'icon': '🖼',
        'api_id': 'img2img-google/nano-banana-pro-edit-multi',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Точное мульти-редактирование',
        'multi_photo': True,
        'prompt_tips': '📝 Описывайте изменения простыми фразами на русском языке.\n\n• Чтобы изменить цвет волос: \"сделай волосы рыжими\"\n• Чтобы добавить объект: \"добавь очки в чёрной оправе\"\n• Несколько правок сразу: \"убери фон, сделай ч/б, добавь надпись\"\n\n💡 Можно загрузить до 10 фото — модель объединит их в одну сцену.\n⚠️ Не меняйте композицию кардинально — модель лучше делает локальные правки.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Предметная съёмка'],
        'supports_upscale': True,
        'supports_inpaint': False,
    },
    'nano-banana-2': {
        'name': 'Nano Banana 2 Edit',
        'icon': '🖼',
        'api_id': 'img2img-google/nano-banana-2-edit-multi',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Новейшая версия мульти-редактирования',
        'multi_photo': True,
        'prompt_tips': '📝 Промпты пишите на русском, простым языком.\n\n• \"замени фон на пляж с пальмами\"\n• \"сделай кожу более гладкой, убери морщины\"\n• \"добавь улыбку, осветли фото\"\n\n💡 Эта модель точнее понимает детали, чем первая версия. Можно комбинировать изменения.\n📸 Поддерживает до 10 фото для склейки в одну сцену.\n🔍 Результат можно увеличить (upscale).',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Товарная съёмка'],
        'supports_upscale': True,
        'supports_inpaint': False,
    },
    'flux-klein': {
        'name': 'FLUX 2 Klein 4B',
        'icon': '🔥',
        'api_id': 'img2img-flux/flux-2-klein-4b',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Компактная FLUX модель',
        'multi_photo': True,
        'prompt_tips': '📝 Пишите на русском, описывая желаемый результат.\n\n• \"замени лицо на фото 2, сохранив освещение\"\n• \"объедини оба фото в один интерьер\"\n• \"добавь эффект тумана и тёплый свет\"\n\n💡 FLUX отлично держит фотореализм и детали. Подходит для сложного монтажа.\n📸 Загрузите до 10 фото для объединения.\n🖌 Поддерживает inpainting — можно заменить часть изображения по описанию.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Кино'],
        'supports_upscale': False,
        'supports_inpaint': True,
    },
    'seedream': {
        'name': 'Seedream v4.5 Edit',
        'icon': '🎨',
        'api_id': 'img2img-bytedance/seedream-v4.5-edit-multi',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Художественное редактирование',
        'multi_photo': True,
        'prompt_tips': '🎨 Лучшая для художественной стилизации фото.\n\n• \"перерисуй в стиле Ван Гога\"\n• \"сделай эффект масляной живописи\"\n• \"преврати в аниме-персонажа\"\n• \"добавь неоновые огни в стиле киберпанк\"\n\n💡 Описывайте конкретный стиль или художника. Работает с загруженными фото.\n📸 До 10 фото для объединения.\n🖌 Можно заменять части изображения (inpainting).',
        'style_presets': ['Акварель', 'Масляная живопись', 'Аниме', 'Киберпанк'],
        'supports_upscale': False,
        'supports_inpaint': True,
    },
    'reve': {
        'name': 'Reve Fast Edit',
        'icon': '🚀',
        'api_id': 'img2img-reve-fast-edit-multi',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Быстрое редактирование',
        'multi_photo': False,
        'prompt_tips': '⚡ Самая быстрая модель. Одна правка за раз.\n\n✅ Пишите коротко и конкретно:\n• \"убери фон\"\n• \"сделай чёрно-белым\"\n• \"повысь яркость\"\n• \"добавь виньетку\"\n\n⚠️ Не описывайте сложные сцены — модель делает одно простое изменение.\n📸 Только одно фото за раз (не поддерживает альбомы).',
        'style_presets': ['Фотореализм', 'Минимализм'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'chrono': {
        'name': 'Chrono Edit Thinking',
        'icon': '🧠',
        'api_id': 'img2img-nvidia/chrono-edit-thinking',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Думающая модель',
        'multi_photo': False,
        'prompt_tips': '🧠 Думающая модель — анализирует запрос перед обработкой.\n\n📝 Чем подробнее опишете, тем лучше результат:\n• \"убери человека справа, добавь дерево на его место, согласуй тени и освещение, сделай цветокоррекцию в тёплых тонах\"\n• \"измени выражение лица на улыбку, убери красные глаза, добавь блеск на губы\"\n\n💡 Отлично делает комплексные многошаговые правки.\n🔍 Поддерживает upscale (увеличение разрешения).\n🖌 Поддерживает inpainting (замена части изображения).\n📸 Только одно фото за раз.',
        'style_presets': ['Фотореализм', 'Портрет', 'Кино', 'Фэнтези'],
        'supports_upscale': True,
        'supports_inpaint': True,
    },
    'flash-25': {
        'name': 'Flash 2.5 Edit',
        'icon': '💫',
        'api_id': 'img2img-google/flash-25-edit-multi',
        'provider': 'vsegpt',
        'mode': 'img2img',
        'desc': 'Быстрое мульти-редактирование',
        'multi_photo': True,
        'prompt_tips': '💫 Быстрая и качественная модель от Google.\n\n📝 Пишите на русском, можно сразу несколько инструкций:\n• \"убери фон, добавь снег, одень в зимнюю куртку\"\n• \"сделай фото в стиле Instagram-фильтра, добавь тёплый тон и виньетку\"\n\n💡 Хороша для студийных и уличных фото.\n📸 Поддерживает до 10 фото.\n🔍 Результат можно увеличить (upscale).',
        'style_presets': ['Фотореализм', 'Портрет', 'Студийное фото', 'Уличная съёмка'],
        'supports_upscale': True,
        'supports_inpaint': False,
    },
    'txt-flux-klein-9b': {
        'name': 'FLUX 2 Klein 9B',
        'icon': '⚡',
        'api_id': 'img-flux/flux-2-klein-9b',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'FLUX 9B — качественная генерация по тексту',
        'multi_photo': False,
        'prompt_tips': '⚡ Генерация изображений по тексту. Версия 9B — максимальное качество FLUX.\n\n📝 Опишите сцену подробно на русском:\n• \"девушка в красном платье танцует на крыше небоскрёба, закат, неоновые огни города, кинематографичный свет, глубина резкости\"\n\n💡 Указывайте: объект, окружение, освещение, цвета, настроение, ракурс.\n✅ Чем детальнее промпт, тем качественнее результат.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Кино', 'Фэнтези'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'txt-flux-klein-4b': {
        'name': 'FLUX 2 Klein 4B',
        'icon': '⚡',
        'api_id': 'img-flux/flux-2-klein-4b',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'FLUX 4B — быстрая генерация по тексту',
        'multi_photo': False,
        'prompt_tips': '⚡ Более компактная версия FLUX — быстрее, но качество чуть ниже 9B.\n\n📝 Промпты на русском:\n• \"кот в космическом скафандре сидит в марсианском пейзаже, две луны на небе, стиль фото\"\n• \"роскошный интерьер гостиной в стиле ар-деко, мрамор, золото, панорамные окна\"\n\n💡 Идеальна, когда нужна скорость. Указывайте стиль и детали.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Предмет'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'txt-seedream': {
        'name': 'Seedream v4.5 (стилизация)',
        'icon': '🎭',
        'api_id': 'img-bytedance/seedream-v4.5',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'Стилизация и арт по тексту',
        'multi_photo': False,
        'prompt_tips': '🎨 Генерация изображений в художественных стилях.\n\n📝 Опишите сюжет и укажите стиль:\n• \"портрет девушки в короне из цветов, акварель, мягкие тона\"\n• \"дракон в стиле аниме, парящий над замком, яркие цвета\"\n• \"натюрморт в стиле кубизма, как Пикассо\"\n\n💡 Сильна именно в стилизации — попробуйте пресеты: аниме, акварель, импрессионизм.\n✅ Хорошо смешивает стили: \"аниме + масляная живопись\".',
        'style_presets': ['Акварель', 'Масляная живопись', 'Аниме', 'Импрессионизм'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'txt-flux-pro': {
        'name': 'FLUX 2 Pro',
        'icon': '👑',
        'api_id': 'img-flux/flux-2-pro',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'FLUX Pro — максимальное качество',
        'multi_photo': False,
        'prompt_tips': '👑 Флагманская версия FLUX — максимальное качество.\n\n📝 Промпты на русском, максимально детальные:\n• \"портрет мужчины 50 лет с седой бородой, крупным планом, студийный свет, текстура кожи, поры, морщины, фотореализм 8K\"\n• \"замок на скале над морем, туман, рассвет, кинематографичный свет, глубина резкости, максимальная детализация\"\n\n💡 Добавляйте ключевые слова: \"фотореализм\", \"8K\", \"гипердетализация\", \"студийный свет\".\n⚠️ Генерация дольше, но качество выше.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Студийное фото'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'txt-nano-banana': {
        'name': 'Nano Banana Pro (текст)',
        'icon': '✨',
        'api_id': 'img-google/nano-banana-pro',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'Генерация по тексту',
        'multi_photo': False,
        'prompt_tips': '✨ Генерация по тексту от Google. Лучшая для портретов.\n\n📝 Промпты на русском:\n• \"женщина 30 лет с длинными рыжими волосами, веснушки, зелёные глаза, портрет, мягкий свет\"\n• \"парень в кепке играет на гитаре на крыше, закат, стиль Instagram\"\n\n💡 Отлично справляется с лицами — правильные пропорции, эмоции.\n✅ Подходит для фотореалистичных портретов.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'txt-flash-25': {
        'name': 'Flash 2.5 (текст)',
        'icon': '💫',
        'api_id': 'img-google/flash-25',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'Быстрая генерация по тексту',
        'multi_photo': False,
        'prompt_tips': '💫 Быстрая генерация от Google.\n\n📝 Простые промпты на русском:\n• \"красивый закат на море, пальмы, песок, стиль фото\"\n• \"тарелка с пастой болоньезе на деревянном столе, предметная съёмка\"\n\n💡 Хороша для быстрых результатов. Качество выше среднего.\n✅ Подходит для предметной съёмки и пейзажей.',
        'style_presets': ['Фотореализм', 'Портрет', 'Предметная съёмка'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
    'txt-nano-banana-2': {
        'name': 'Nano Banana 2 (текст)',
        'icon': '✨',
        'api_id': 'img-google/nano-banana-2',
        'provider': 'vsegpt',
        'mode': 'text2img',
        'desc': 'Новейшая генерация по тексту, Pro-качество',
        'multi_photo': False,
        'prompt_tips': '✨ Новая версия генерации от Google — Pro-качество.\n\n📝 Промпты на русском, можно комбинировать стили:\n• \"девушка в кимоно стоит в цветущем саду сакуры, стиль фотореализм, детали одежды, текстура ткани\"\n• \"элегантный интерьер ресторана с хрустальной люстрой, вечерний свет, товарная съёмка\"\n\n💡 Улучшенная детализация по сравнению с первой версией.\n✅ Отлично подходит для товарной и предметной съёмки.',
        'style_presets': ['Фотореализм', 'Портрет', 'Пейзаж', 'Товарная съёмка'],
        'supports_upscale': False,
        'supports_inpaint': False,
    },
}

DEFAULT_MODEL = 'nano-banana-2'

MODEL_PRICING = {
    'nano-banana': {'cost_rub': 34.0, 'label': '34 ₽'},
    'nano-banana-2': {'cost_rub': 23.0, 'label': '23 ₽'},
    'flux-klein': {'cost_rub': 12.0, 'label': '12 ₽'},
    'seedream': {'cost_rub': 15.0, 'label': '15 ₽'},
    'reve': {'cost_rub': 3.2, 'label': '3.2 ₽'},
    'chrono': {'cost_rub': 6.0, 'label': '6 ₽'},
    'flash-25': {'cost_rub': 13.0, 'label': '13 ₽'},
    'txt-flux-klein-9b': {'cost_rub': 12.0, 'label': '12 ₽'},
    'txt-flux-klein-4b': {'cost_rub': 12.0, 'label': '12 ₽'},
    'txt-seedream': {'cost_rub': 15.0, 'label': '15 ₽'},
    'txt-flux-pro': {'cost_rub': 12.0, 'label': '12 ₽'},
    'txt-nano-banana': {'cost_rub': 34.0, 'label': '34 ₽'},
    'txt-nano-banana-2': {'cost_rub': 23.0, 'label': '23 ₽'},
    'txt-flash-25': {'cost_rub': 13.0, 'label': '13 ₽'},
}

PACKAGES = {
    'pack_10': {'generations': 10, 'price': 199, 'label': '10 генераций — 199 ₽'},
    'pack_50': {'generations': 50, 'price': 799, 'label': '50 генераций — 799 ₽'},
    'pack_100': {'generations': 100, 'price': 1399, 'label': '100 генераций — 1399 ₽'},
}

ASPECT_RATIOS = {
    'square': {'size': '1024x1024', 'label': '1:1 Квадрат', 'icon': '⬜'},
    'portrait': {'size': '768x1344', 'label': '9:16 Портрет', 'icon': '📱'},
    'landscape': {'size': '1344x768', 'label': '16:9 Ландшафт', 'icon': '🖼'},
    'portrait_43': {'size': '896x1152', 'label': '3:4 Портрет', 'icon': '📷'},
    'landscape_43': {'size': '1152x896', 'label': '4:3 Ландшафт', 'icon': '🏞'},
}
DEFAULT_RATIO = 'square'

# Style presets for the community
STYLE_PRESETS = {
    'photorealistic': {
        'name': 'Фотореализм',
        'en_prompt': 'photorealistic, hyperdetailed, 8k, highly detailed skin texture, natural lighting',
        'ru_prompt': 'фотореализм, гипердетализация, 8k, текстура кожи, естественное освещение',
        'icon': '📷',
        'models': ['txt-flux-pro', 'txt-flux-klein-9b', 'txt-flux-klein-4b', 'txt-nano-banana-2',
                    'flux-klein', 'nano-banana', 'nano-banana-2', 'flash-25', 'chrono', 'reve'],
    },
    'portrait': {
        'name': 'Портрет',
        'en_prompt': 'portrait photography, professional studio lighting, soft focus background, bokeh',
        'ru_prompt': 'портретная фотография, профессиональный студийный свет, мягкий фон, боке',
        'icon': '👤',
        'models': ['txt-flux-pro', 'txt-flux-klein-9b', 'txt-nano-banana-2', 'txt-flash-25',
                    'nano-banana', 'nano-banana-2', 'flash-25', 'chrono'],
    },
    'anime': {
        'name': 'Аниме',
        'en_prompt': 'anime style, anime artwork, manga style, cel shading, vibrant colors',
        'ru_prompt': 'стиль аниме, аниме-арт, манга, сел-шейдинг, яркие цвета',
        'icon': '🎌',
        'models': ['txt-seedream', 'seedream', 'txt-nano-banana-2'],
    },
    'watercolor': {
        'name': 'Акварель',
        'en_prompt': 'watercolor painting, soft wash, artistic, paper texture, watercolor effect',
        'ru_prompt': 'акварель, мягкие переходы, художественный стиль, текстура бумаги',
        'icon': '🎨',
        'models': ['txt-seedream', 'seedream'],
    },
    'oil_painting': {
        'name': 'Масляная живопись',
        'en_prompt': 'oil painting, thick brush strokes, canvas texture, renaissance style, baroque',
        'ru_prompt': 'масляная живопись, густые мазки, текстура холста, ренессанс, барокко',
        'icon': '🖼',
        'models': ['txt-seedream', 'seedream', 'txt-flux-klein-9b'],
    },
    'cyberpunk': {
        'name': 'Киберпанк',
        'en_prompt': 'cyberpunk, neon lights, dark rainy street, futuristic city, holographic',
        'ru_prompt': 'киберпанк, неоновые огни, тёмная дождливая улица, футуристический город',
        'icon': '🌆',
        'models': ['txt-flux-pro', 'txt-flux-klein-9b', 'seedream', 'chrono'],
    },
    'cinematic': {
        'name': 'Кино',
        'en_prompt': 'cinematic, film grain, anamorphic lens, movie lighting, dramatic composition',
        'ru_prompt': 'кинематографичный, зернистость плёнки, анаморфный объектив, драматичный свет',
        'icon': '🎬',
        'models': ['txt-flux-pro', 'txt-flux-klein-9b', 'txt-flux-klein-4b', 'flux-klein', 'chrono'],
    },
    'fantasy': {
        'name': 'Фэнтези',
        'en_prompt': 'fantasy art, magical, ethereal, glowing elements, mythical creatures, epic landscape',
        'ru_prompt': 'фэнтези, магия, эфирное, светящиеся элементы, мифические существа',
        'icon': '🐉',
        'models': ['txt-flux-pro', 'txt-flux-klein-9b', 'chrono', 'seedream'],
    },
    'product': {
        'name': 'Товарная съёмка',
        'en_prompt': 'product photography, clean white background, studio lighting, commercial, sharp focus',
        'ru_prompt': 'предметная съёмка, чистый белый фон, студийный свет, коммерческая, чёткий фокус',
        'icon': '📦',
        'models': ['txt-nano-banana-2', 'txt-flash-25', 'flash-25', 'nano-banana-2'],
    },
    'minimalist': {
        'name': 'Минимализм',
        'en_prompt': 'minimalist, simple, clean, negative space, geometric, less is more, pastel colors',
        'ru_prompt': 'минимализм, простота, чистота, негативное пространство, геометрия, пастельные тона',
        'icon': '◻',
        'models': ['reve', 'txt-flash-25', 'txt-flux-klein-4b'],
    },
}

MULTI_PHOTO_MODELS = [k for k, v in MODELS.items() if v.get('multi_photo')]

CORS = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Content-Type': 'application/json'
}
