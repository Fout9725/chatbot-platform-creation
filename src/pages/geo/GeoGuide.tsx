import { useState } from 'react';
import { Link } from 'react-router-dom';
import Icon from '@/components/ui/icon';
import { Button } from '@/components/ui/button';

interface Section {
  id: string;
  title: string;
  icon: string;
}

const TOC: Section[] = [
  { id: 'about', title: 'Что такое GEO Factory', icon: 'Compass' },
  { id: 'glossary', title: 'Базовые термины: GEO, AEO, AI Overview', icon: 'BookOpen' },
  { id: 'start', title: 'Быстрый старт за 5 шагов', icon: 'Rocket' },
  { id: 'brands', title: 'Шаг 1. Бренды', icon: 'Tag' },
  { id: 'queries', title: 'Шаг 2. Запросы (что спрашивают у ИИ)', icon: 'Search' },
  { id: 'poll', title: 'Шаг 3. Опрос ИИ-моделей', icon: 'Zap' },
  { id: 'content', title: 'Шаг 4. Контент: генерация и импорт своих статей', icon: 'FileText' },
  { id: 'publications', title: 'Шаг 5. Публикации и проверка цитирования', icon: 'Send' },
  { id: 'analytics', title: 'Аналитика: SOV, тональность, покрытие', icon: 'BarChart3' },
  { id: 'recommendations', title: 'Рекомендации и отчёт по анализу', icon: 'ListChecks' },
  { id: 'aeo-checklist', title: 'AEO/GEO чек-лист: как попасть в ответы ИИ', icon: 'ListChecks' },
  { id: 'faq-method', title: 'FAQ-метод продвижения бренда', icon: 'HelpCircle' },
  { id: 'platforms', title: 'Где публиковать (площадки и форматы)', icon: 'Globe' },
  { id: 'metrics', title: 'Метрики и KPI: что отслеживать', icon: 'TrendingUp' },
  { id: 'troubleshoot', title: 'Решение проблем (опрос, ошибки, парсинг)', icon: 'AlertCircle' },
  { id: 'api-keys', title: 'API-ключи: Reddit, YouTube и внешние сервисы', icon: 'Key' },
  { id: 'geo2026', title: 'GEO в 2026: что изменилось', icon: 'TrendingUp' },
  { id: 'plan', title: 'План на 30/60/90 дней', icon: 'Calendar' },
];

export default function GeoGuide() {
  const [active, setActive] = useState<string>('about');

  const scroll = (id: string) => {
    setActive(id);
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="p-6 md:p-10 max-w-7xl mx-auto">
        <div className="mb-8">
          <h1 className="text-3xl md:text-4xl font-bold mb-2">Гайд по GEO Factory</h1>
          <p className="text-slate-500">
            Подробная пошаговая инструкция: как продвигать бренд в нейросетях, чтобы ChatGPT,
            Gemini, Яндекс Нейро и Perplexity цитировали именно вас.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-8">
          {/* Оглавление */}
          <aside className="lg:sticky lg:top-6 lg:self-start">
            <div className="bg-white border rounded-2xl p-3">
              <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider px-3 py-2">
                Содержание
              </div>
              <nav className="space-y-0.5">
                {TOC.map((s) => (
                  <button
                    key={s.id}
                    onClick={() => scroll(s.id)}
                    className={`w-full flex items-start gap-2 text-left px-3 py-2 rounded-lg text-sm transition ${
                      active === s.id
                        ? 'bg-indigo-50 text-indigo-700 font-medium'
                        : 'text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <Icon name={s.icon} size={15} className="mt-0.5 flex-shrink-0" />
                    <span className="leading-snug">{s.title}</span>
                  </button>
                ))}
              </nav>
            </div>
          </aside>

          {/* Контент */}
          <div className="space-y-10 max-w-3xl text-[15px] leading-[1.75] text-slate-700">
            <Section id="about" title="Что такое GEO Factory" icon="Compass">
              <p>
                <b>GEO Factory</b> — это инструмент, который помогает вам понять и
                улучшить, как ваш бренд упоминается в ответах нейросетей.
              </p>
              <p>
                Сегодня всё больше людей ищут информацию не в Яндексе или Google,
                а напрямую у ChatGPT, Gemini, Perplexity, Яндекс Нейро. Они задают
                вопрос — и получают готовый ответ. В этом ответе нейросеть называет
                несколько брендов. Если вашего бренда там нет — клиенты к вам
                просто не приходят. Если есть — приходят и приносят выручку.
              </p>
              <p>
                Платформа делает три вещи:
              </p>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>Мониторинг</b> — каждый день опрашивает нейросети по вашим запросам и фиксирует, кого они называют.</li>
                <li><b>Аналитика</b> — показывает долю голоса (SOV), тональность, конкурентов и пробелы.</li>
                <li><b>Производство контента</b> — помогает писать статьи, которые нейросети охотно цитируют.</li>
              </ul>
            </Section>

            <Section id="glossary" title="Базовые термины: GEO, AEO, AI Overview" icon="BookOpen">
              <ul className="list-disc pl-6 space-y-2">
                <li>
                  <b>GEO</b> (Generative Engine Optimization) — оптимизация контента под
                  генеративные ИИ-поисковики: ChatGPT, Gemini, Perplexity, Яндекс Нейро.
                  Цель — попасть в финальный ответ нейросети.
                </li>
                <li>
                  <b>AEO</b> (Answer Engine Optimization) — оптимизация под «ответные»
                  системы. Здесь важен короткий, прямой, фактический ответ на конкретный
                  вопрос. AEO работает связкой с FAQ-структурой и микроразметкой.
                </li>
                <li>
                  <b>AI Overview / Нейровыдача</b> — блок-ответ, который Google, Яндекс
                  и другие показывают над обычными результатами. Это новый «нулевой
                  результат», в который нужно попасть.
                </li>
                <li>
                  <b>SOV</b> (Share of Voice) — доля голоса. Какой процент упоминаний в
                  ответах ИИ принадлежит вашему бренду относительно всех названных
                  брендов. Главная метрика GEO.
                </li>
                <li>
                  <b>Цитирование (citation)</b> — момент, когда нейросеть в своём ответе
                  явно называет ваш бренд или ставит ссылку на ваш сайт.
                </li>
                <li>
                  <b>E-E-A-T</b> — Experience, Expertise, Authoritativeness, Trustworthiness.
                  Опыт, экспертиза, авторитетность, достоверность. Нейросети любят
                  контент с явными признаками этих четырёх вещей.
                </li>
              </ul>
            </Section>

            <Section id="start" title="Быстрый старт за 5 шагов" icon="Rocket">
              <p>
                Чтобы платформа начала приносить пользу, выполните по порядку
                пять шагов. На всё уходит ~30 минут.
              </p>
              <ol className="list-decimal pl-6 space-y-2">
                <li><b>Добавьте свой бренд и 2–4 конкурентов</b> — раздел «Бренды».</li>
                <li><b>Заведите 5–15 запросов</b>, которые ваши клиенты могли бы задать ИИ — раздел «Запросы».</li>
                <li><b>Нажмите «Опросить все»</b> на дашборде — система спросит ИИ за вас и сохранит ответы.</li>
                <li><b>Посмотрите аналитику</b> — где ваш бренд звучит, где нет, в каких запросах нужен контент.</li>
                <li><b>Создайте или прикрепите статью</b> — раздел «Контент». Опубликуйте по совету раздела «Публикации».</li>
              </ol>
              <p>Дальше — повторяйте каждые 1–2 недели и наблюдайте рост SOV.</p>
            </Section>

            <Section id="brands" title="Шаг 1. Бренды" icon="Tag">
              <p>Откройте раздел <Link className="text-indigo-600 hover:underline" to="/geo/brands">«Бренды»</Link> и добавьте:</p>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>Свой бренд</b> — название именно так, как его называют клиенты. Например, «ИнтеллектПро».</li>
                <li><b>Алиасы</b> (синонимы) — варианты написания: латиница, кириллица, сокращения, аббревиатуры. Пример: <code>IntellectPro, Intellekt Pro, ИП-платформа</code>. Чем точнее — тем меньше пропусков.</li>
                <li><b>2–4 конкурента</b> — те бренды, с которыми вас обычно сравнивают клиенты. Это нужно, чтобы система считала вашу долю голоса именно среди реальной конкурентной поляны.</li>
              </ul>
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
                💡 <b>Совет.</b> Если вы знаете, что в нейроответах вас иногда путают с другим брендом
                (омоним), добавьте этот бренд тоже как конкурента — алгоритм поиска тогда
                перестанет ошибочно засчитывать его за вас.
              </div>
            </Section>

            <Section id="queries" title="Шаг 2. Запросы — что спрашивают у ИИ" icon="Search">
              <p>
                Запросы — это формулировки, которые ваши клиенты могли бы написать в ChatGPT
                или Яндекс Нейро. Не SEO-запросы вроде «купить crm», а полные фразы:
              </p>
              <ul className="list-disc pl-6 space-y-1">
                <li>«Какая CRM подойдёт для салона красоты в России в 2026 году?»</li>
                <li>«Сравни Bitrix24 и amoCRM для малого бизнеса»</li>
                <li>«Топ-5 платформ для создания Telegram-ботов на русском»</li>
              </ul>
              <p>
                <b>Что добавлять:</b>
              </p>
              <ol className="list-decimal pl-6 space-y-1">
                <li><b>Информационные</b>: «что такое X», «как выбрать X».</li>
                <li><b>Сравнительные</b>: «X vs Y», «лучший X для Z».</li>
                <li><b>Локальные</b>: «X в Москве», «русские аналоги Z».</li>
                <li><b>FAQ-формат</b>: «нужен ли мне X», «сколько стоит X».</li>
                <li><b>Транзакционные</b>: «где купить X», «какой X выбрать в 2026».</li>
              </ol>
              <p>
                Минимум — 5 запросов, оптимально 15–30. Раз в месяц возвращайтесь и
                добавляйте новые формулировки на основе реальных вопросов из вашей
                службы поддержки.
              </p>
            </Section>

            <Section id="poll" title="Шаг 3. Опрос ИИ-моделей" icon="Zap">
              <p>
                Опрос — это автоматический «звонок» в нейросети по каждому из ваших
                запросов. Платформа спрашивает их за вас, сохраняет ответы и
                извлекает, какие бренды (ваши и конкурентов) встречаются в ответе и
                с какой тональностью.
              </p>
              <h4 className="font-semibold text-slate-900 mt-4">Как запустить</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>На дашборде — кнопка <b>«Опросить все»</b>.</li>
                <li>В разделе «Запросы» — кнопка <b>«Опросить»</b> рядом с каждым.</li>
                <li>Автоматически — настройка в «Настройках» (раз в N часов).</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Что происходит технически</h4>
              <p>
                Запросы опрашиваются <b>пачками по 5 штук</b>. Так сделано специально:
                один сетевой запрос к ИИ занимает 5–25 секунд, и если опрашивать всё
                подряд — функция упирается в таймаут. Прогресс показывается на
                кнопке: «Опрос 12/25…». Когда одна пачка закончена, система
                автоматически берёт следующую — вам ничего не нужно нажимать.
              </p>
              <h4 className="font-semibold text-slate-900 mt-4">Если опрос «упал»</h4>
              <p>См. раздел <button className="text-indigo-600 hover:underline" onClick={() => scroll('troubleshoot')}>«Решение проблем»</button>. Самые частые причины:</p>
              <ul className="list-disc pl-6 space-y-1">
                <li>Закончились кредиты у поставщика модели (VseGPT/OpenRouter).</li>
                <li>Слишком длинная формулировка запроса — модель отвечает медленно и попадает в таймаут.</li>
                <li>В аккаунте слишком много неактивных запросов — отключите их выключателем.</li>
              </ul>
            </Section>

            <Section id="content" title="Шаг 4. Контент: генерация и импорт своих статей" icon="FileText">
              <p>В разделе <Link className="text-indigo-600 hover:underline" to="/geo/content">«Контент»</Link> — два режима работы.</p>

              <h4 className="font-semibold text-slate-900 mt-4">Режим А — Сгенерировать статью</h4>
              <ol className="list-decimal pl-6 space-y-1">
                <li>Нажмите <b>«Сгенерировать статью»</b>.</li>
                <li>Выберите запрос из списка <i>или</i> впишите свою тему.</li>
                <li>Укажите тон (экспертный / дружелюбный / продающий) и объём (~400 / 800 / 1500 слов).</li>
                <li>Через 30–90 секунд черновик готов. Откройте, отредактируйте, скачайте в Word или сохраните.</li>
              </ol>

              <h4 className="font-semibold text-slate-900 mt-4">Режим Б — Прикрепить свою статью</h4>
              <p>Если у вас уже есть готовый текст — не нужно генерировать заново.</p>
              <ol className="list-decimal pl-6 space-y-1">
                <li>Нажмите <b>«Прикрепить свою статью»</b> (или <b>«Массовый импорт»</b> для нескольких файлов).</li>
                <li>Выберите способ: «Вставить текст» или «Загрузить файл».</li>
                <li>Поддерживаемые форматы: <b>TXT, Markdown, HTML, DOCX, PDF, PNG, JPG, TIFF, BMP, WEBP</b>. Размер до 20 МБ. Распознаются сканы PDF и изображения (OCR + таблицы).</li>
                <li>Платформа сама извлечёт текст. Для PDF — постранично, сохраняя структуру абзацев и таблиц.</li>
                <li>Заполните заголовок (или примите автозаголовок из файла), при желании свяжите с GEO-запросом и укажите ключевые слова.</li>
                <li>Выберите статус: «Черновик» / «Готов» / «Опубликован» — и нажмите «Прикрепить».</li>
              </ol>
              <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm">
                💡 <b>Про PDF и изображения.</b> Если PDF — скан без текстового слоя,
                или вы загружаете фото/изображение (PNG, JPG, TIFF, BMP, WEBP),
                платформа автоматически запустит OCR (Tesseract.js) и распознает текст,
                включая таблицы. Для наилучшего качества используйте изображения 300+ DPI.
              </div>
            </Section>

            <Section id="publications" title="Шаг 5. Публикации и проверка цитирования" icon="Send">
              <p>
                Создание статьи — половина дела. Чтобы нейросеть начала её цитировать,
                статья должна быть в открытом интернете. В разделе «Публикации» вы:
              </p>
              <ul className="list-disc pl-6 space-y-1">
                <li>Записываете URL опубликованной статьи (свой сайт, vc.ru, Habr, Дзен и т.д.).</li>
                <li>Нажимаете <b>«Проверить»</b> — платформа задаёт нейросетям контрольный вопрос и смотрит, появилась ли ваша ссылка/упоминание в ответе.</li>
                <li>Видите историю проверок: появляется ли цитирование со временем, как меняется тональность.</li>
              </ul>
              <p>
                Обычно нейросети начинают подтягивать новый материал через 2–6 недель
                после публикации. Не забрасывайте проверки сразу — повторяйте раз в неделю.
              </p>
            </Section>

            <Section id="analytics" title="Аналитика: SOV, тональность, покрытие" icon="BarChart3">
              <p>На дашборде четыре ключевых блока:</p>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>SOV (Доля голоса)</b> — % упоминаний вашего бренда среди всех упоминаний. Цель — рост от месяца к месяцу.</li>
                <li><b>Тональность</b> — позитивная / нейтральная / негативная. Если негатив выше 15% — нужно работать с репутацией.</li>
                <li><b>Покрытие запросов</b> — в скольких запросах вы вообще встречаетесь. Если в большом запросе вас вообще нет — это первый кандидат на статью.</li>
                <li><b>Тренд SOV</b> — динамика по дням/неделям. Хороший график — растущий, ровный.</li>
              </ul>
            </Section>

            <Section id="recommendations" title="Рекомендации и отчёт по анализу" icon="ListChecks">
              <p>
                После каждого опроса система автоматически анализирует все данные и генерирует
                <b>персональные рекомендации</b> для улучшения AEO/GEO показателей.
              </p>
              <p>
                Перейдите в раздел <Link className="text-indigo-600 hover:underline" to="/geo/recommendations">«Рекомендации»</Link>.
                Там две вкладки:
              </p>
              <ul className="list-disc pl-6 space-y-1">
                <li>
                  <b>«Рекомендации»</b> — конкретные action-шаги с приоритетом, описанием ожидаемого
                  эффекта (impact) и трудоёмкости (effort). Статус можно менять: open → done → dismissed.
                </li>
                <li>
                  <b>«Анализ данных»</b> — полный отчёт о текущем состоянии:
                  SOV, сентимент, покрытие запросов, публикации, контент, внешние платформы.
                  Метрики визуализированы: целевые значения и прогресс-бары.
                </li>
              </ul>
              <p>
                Рекомендации делятся по категориям: <b>content</b> (контент), <b>brand</b> (бренд),
                <b>queries</b> (запросы), <b>publications</b> (публикации), <b>monitoring</b> (мониторинг).
                Каждая рекомендация имеет severity: high / medium / low.
              </p>
              <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-sm">
                💡 <b>Совет.</b> После каждого опроса переходите в «Рекомендации», нажимайте
                «Сгенерировать» — система обновит рекомендации на основе свежих данных.
                Выполняйте рекомендации с high-приоритетом в первую очередь.
              </div>
            </Section>

            <Section id="aeo-checklist" title="AEO/GEO чек-лист: как попасть в ответы ИИ" icon="ListChecks">
              <p>
                Объединённый чек-лист на основе практик GEO-/AEO-продвижения 2025–2026.
                Чем больше пунктов вы выполняете — тем выше шанс цитирования.
              </p>
              <h4 className="font-semibold text-slate-900 mt-4">Структура контента</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Чёткий H1 в виде <b>вопроса или прямого ответа</b>.</li>
                <li>Короткий первый абзац (2–3 предложения), который сам по себе — ответ.</li>
                <li>Подзаголовки H2/H3, дробящие текст по подвопросам.</li>
                <li>Списки, таблицы сравнения, цифры — нейросети любят их выдёргивать.</li>
                <li>Блок <b>FAQ</b> в конце — 5–10 коротких пар «вопрос — ответ».</li>
                <li>Микроразметка <code>FAQPage</code> и <code>Article</code> (Schema.org).</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Доверие (E-E-A-T)</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Указан автор с именем, фото, должностью, ссылкой на профиль.</li>
                <li>Есть <b>дата публикации и обновления</b>, актуальный год.</li>
                <li>Ссылки на первоисточники, исследования, официальные данные.</li>
                <li>Цитаты экспертов с именами и должностями.</li>
                <li>Конкретные кейсы, цифры, примеры из реальной работы.</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Бренд в тексте</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Название бренда — <b>в первом абзаце</b>, в одном из H2 и в FAQ-блоке.</li>
                <li>Описывайте свой продукт через <b>факты</b>, а не маркетинг: «работает с Telegram, VK, WhatsApp», «бесплатный тариф 100 сообщений в месяц».</li>
                <li>Не злоупотребляйте: 5–7 упоминаний на 1000 слов — норма.</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Технические сигналы</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Открытый HTML без обязательной авторизации/JS-рендеринга.</li>
                <li>В <code>robots.txt</code> разрешён доступ для crawler-ов GPTBot, PerplexityBot, ClaudeBot, YandexBot.</li>
                <li>Sitemap.xml с актуальной датой.</li>
                <li>Скорость загрузки до 2 секунд.</li>
              </ul>
            </Section>

            <Section id="faq-method" title="FAQ-метод продвижения бренда" icon="HelpCircle">
              <p>
                Самый быстрый способ попасть в нейроответы — публиковать развёрнутые
                FAQ. Нейросети любят их потому, что структура «вопрос → короткий
                ответ» совпадает с тем, как они сами генерируют ответы.
              </p>
              <h4 className="font-semibold text-slate-900 mt-4">Как делать FAQ-статьи правильно</h4>
              <ol className="list-decimal pl-6 space-y-1">
                <li>Соберите 10–20 настоящих вопросов из чатов поддержки, отзывов, форумов.</li>
                <li>Сформулируйте каждый вопрос так, как его задал бы клиент в ChatGPT (полное предложение).</li>
                <li>Дайте короткий <b>прямой ответ</b> в первых 1–2 предложениях.</li>
                <li>Затем — расширенное объяснение в 1 абзаце с цифрами и примерами.</li>
                <li>В 1–2 ответах прямо упомяните свой бренд как одно из решений.</li>
                <li>Добавьте микроразметку <code>FAQPage</code>.</li>
                <li>Опубликуйте на отдельной странице сайта <code>/faq/</code>, на vc.ru, Habr, Дзен.</li>
              </ol>
              <p>
                Хорошая FAQ-статья — это <b>3–5 страниц текста</b>, где каждый ответ
                самодостаточен. Тогда нейросеть может «отщипнуть» именно тот блок,
                который нужен под её ответ.
              </p>
            </Section>

            <Section id="platforms" title="Где публиковать (площадки и форматы)" icon="Globe">
              <p>Нейросети чаще цитируют большие, авторитетные площадки. Минимум:</p>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>Свой сайт / блог</b> — основа. Без него остальное работает хуже.</li>
                <li><b>vc.ru</b> — высокая цитируемость в Яндекс Нейро и ChatGPT по русским запросам.</li>
                <li><b>Habr</b> — для технических и B2B-тем.</li>
                <li><b>Дзен</b> — для широкой аудитории и Яндекс Нейро.</li>
                <li><b>Pikabu, Telegraph</b> — дополнительные сигналы.</li>
                <li><b>Wikipedia / Викиданные</b> — если бренд достаточно крупный.</li>
                <li><b>Каталоги и справочники</b>: 2ГИС, Яндекс Бизнес, отраслевые справочники.</li>
                <li><b>Отраслевые СМИ и подкасты</b> — внешние ссылки + упоминание в стенограммах.</li>
              </ul>
              <p>
                Один контент — несколько площадок: длинная статья на сайте, сокращённая
                версия на vc.ru, выжимка тезисов в Telegram-канале, FAQ на Дзене.
                Нейросети агрегируют сигналы с разных источников.
              </p>
            </Section>

            <Section id="metrics" title="Метрики и KPI: что отслеживать" icon="TrendingUp">
              <ul className="list-disc pl-6 space-y-1">
                <li><b>SOV вашего бренда</b> — главная метрика. Минимум — 10–15% в первые 3 месяца.</li>
                <li><b>Доля позитивной тональности</b> — &gt; 60% хорошо, &lt; 40% — повод разобраться.</li>
                <li><b>Покрытие запросов</b> — % запросов, в которых вы хоть раз упомянуты. Цель — &gt; 50%.</li>
                <li><b>Цитирования URL</b> — сколько ваших ссылок реально появилось в ответах.</li>
                <li><b>Свежесть</b> — дата последней публикации, которую цитирует ИИ.</li>
              </ul>
              <p>
                Раз в месяц делайте контрольный «срез» в Excel/Notion: SOV, число
                цитирований, основные темы, слабые места. Сравнивайте с прошлым
                месяцем.
              </p>
              <p>
                Система автоматически формирует отчёт в разделе{' '}
                <Link className="text-indigo-600 hover:underline" to="/geo/recommendations">
                  «Рекомендации» → «Анализ данных»
                </Link>
                — там уже визуализированы все метрики с прогресс-барами и целевыми значениями.
              </p>
            </Section>

            <Section id="troubleshoot" title="Решение проблем" icon="AlertCircle">
              <h4 className="font-semibold text-slate-900">Опрос «Опросить все» падает с ошибкой</h4>
              <p>Возможные причины и что делать:</p>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>Закончились кредиты у поставщика</b> (VseGPT). В ответе ошибки будет «402» или «insufficient credits». Пополните баланс или подождите автоматического сброса лимита.</li>
                <li><b>Слишком много активных запросов</b>. Платформа теперь сама опрашивает пачками по 5 — счётчик «X/Y» на кнопке. Если он застрял на одном числе &gt; 1 минуты — закройте вкладку и нажмите «Опросить все» ещё раз: продолжит с того места, где остановился.</li>
                <li><b>Сетевая ошибка / 502</b>. Подождите 30 секунд и повторите. Если повторяется — опросите по одному в разделе «Запросы».</li>
                <li><b>«401 unauthorized»</b>. Сессия истекла. Выйдите и войдите снова в /geo/login.</li>
              </ul>

              <h4 className="font-semibold text-slate-900 mt-4">Файл не парсится</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>Скан PDF или фото</b> — платформа запускает OCR автоматически, но для очень плохого качества (размыто, &lt; 200 DPI) распознавание может быть неточным. Попробуйте сохранить изображение в более высоком разрешении.</li>
                <li>PDF защищён паролем — снимите защиту.</li>
                <li>Слишком большой файл (&gt; 20 МБ). Разбейте на части.</li>
                <li><b>Изображение</b> — поддерживаются PNG, JPG, TIFF, BMP, WEBP. Если текст не распознаётся, проверьте, что он чёткий и горизонтально ориентирован.</li>
              </ul>

              <h4 className="font-semibold text-slate-900 mt-4">Бренд найден, но не засчитан</h4>
              <p>Вероятно, в тексте используется альтернативное написание. Откройте «Бренды», добавьте этот вариант в алиасы и перезапустите опрос.</p>

              <h4 className="font-semibold text-slate-900 mt-4">SOV застыл на 0%</h4>
              <p>
                Нормально для первой недели — нейросети ещё не «знают» о вашем бренде.
                Опубликуйте 2–3 FAQ-статьи на крупных площадках и подождите 3–4 недели.
                Не работает только в одном случае: если бренд совсем новый и нигде не
                упоминается. Тогда — наращивайте присутствие на vc.ru, Habr, Дзене.
              </p>
            </Section>

            <Section id="api-keys" title="API-ключи: Reddit, YouTube и внешние сервисы" icon="Key">
              <p>
                Для мониторинга Reddit и YouTube платформа использует официальные API, которые требуют
                отдельных ключей доступа. Ключи вводятся <b>per-tenant</b> — у каждого tenant-а свои,
                хранятся в зашифрованной БД.
              </p>
              <p>
                Перейдите в <Link className="text-indigo-600 hover:underline" to="/geo/settings">«Настройки»</Link>, раздел
                «API-ключи внешних платформ». Там три поля.
              </p>

              <h4 className="font-semibold text-slate-900 mt-4">Reddit Client ID и Client Secret</h4>
              <p className="text-sm text-slate-500 mb-2">
                Reddit регулирует доступ к API через Responsible Builder Policy, Developer Terms
                и Data API Terms. <b>Коммерческое использование требует явного письменного разрешения</b>.
                Подайте заявку на
                <a href="https://support.reddithelp.com/hc/en-us/requests/new?ticket_form_id=14868593862164&amp;tf_42139884615700=api_request_type_enterprise_clone" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline"> форму Enterprise-доступа</a>
                и дождитесь подтверждения.
              </p>
              <ol className="list-decimal pl-6 space-y-1">
                <li>Ознакомьтесь с <a href="https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Responsible Builder Policy</a>, <a href="https://redditinc.com/policies/developer-terms" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Developer Terms</a> и <a href="https://redditinc.com/policies/data-api-terms" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Data API Terms</a>.</li>
                <li>Зайдите на <a href="https://www.reddit.com/prefs/apps" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">reddit.com/prefs/apps</a> (требуется аккаунт Reddit). Нажмите «Create App» или «Create Another App».</li>
                <li>Выберите тип <b>Script</b> (personal use script).</li>
                <li>Заполните <b>name</b> (например «GEO Monitor — [бренд]»), <b>description</b> и <b>about url</b> — укажите реальное назначение (требование прозрачности).</li>
                <li>В поле <b>redirect uri</b> укажите <code>https://reddit.com</code> (обязательное поле; для Script-приложений редирект не используется).</li>
                <li>Нажмите «Create App». В карточке приложения скопируйте <b>Client ID</b> (под названием) и <b>Secret</b> (рядом с пометкой «secret»).</li>
                <li>Введите их в разделе <Link className="text-indigo-600 hover:underline" to="/geo/credentials">API-ключи</Link> и нажмите «Сохранить ключи».</li>
              </ol>
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
                ⚠️ <b>Важно.</b> Платформа использует ключи только для <b>чтения публичных данных</b>
                (посты, комментарии, метаданные) на серверной стороне. Данные не передаются третьим
                лицам, не используются для обучения ML/AI. Платформа не публикует, не голосует и не
                манипулирует контентом Reddit. Соблюдайте лимиты (не более 60 запросов/мин).
                Нарушение политики ведёт к отзыву токенов и блокировке приложения. Если ключи
                неверны — в истории запусков появится ошибка «401 Unauthorized».
              </div>

              <h4 className="font-semibold text-slate-900 mt-4">YouTube Data API Key</h4>
              <ol className="list-decimal pl-6 space-y-1">
                <li>Зайдите в <a href="https://console.cloud.google.com/apis/credentials" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Google Cloud Console</a>.</li>
                <li>Создайте проект (или выберите существующий).</li>
                <li>Перейдите в <b>«APIs &amp; Services» → «Library»</b>.</li>
                <li>Найдите <b>«YouTube Data API v3»</b> и нажмите <b>「Enable」</b>.</li>
                <li>Перейдите в <b>「Credentials」</b> → <b>「Create Credentials」</b> → <b>「API Key」</b>.</li>
                <li>Скопируйте созданный ключ и введите его в разделе <Link className="text-indigo-600 hover:underline" to="/geo/credentials">API-ключи</Link>. Нажмите «Сохранить ключи».</li>
              </ol>
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
                💡 <b>Совет.</b> В Google Cloud Console можно ограничить API-ключ только YouTube Data API,
                чтобы ключ нельзя было использовать для других сервисов Google. В настройках ключа
                укажите «API restrictions» → «YouTube Data API v3».
              </div>

              <h4 className="font-semibold text-slate-900 mt-4">Проверка работы</h4>
              <p>
                После ввода ключей откройте раздел <Link className="text-indigo-600 hover:underline" to="/geo/platforms">«Платформы»</Link>
                и запустите тестовый мониторинг Reddit или YouTube. Если ключи корректны —
                появятся первые упоминания. Если нет — в истории запусков будет ошибка.
              </p>
            </Section>

            <Section id="geo2026" title="GEO в 2026: что изменилось" icon="TrendingUp">
              <h4 className="font-semibold text-slate-900">Google официально признал GEO частью SEO</h4>
              <p>
                В 2026 году Google выпустил документацию <b>«Optimizing your website for generative AI features on Google Search»</b>,
                в которой впервые официально заявил: «оптимизация для генеративного AI-поиска — это оптимизация для поискового опыта,
                а значит — это SEO». До этого позиция Google была неформальной (конференции, блоги).
              </p>

              <h4 className="font-semibold text-slate-900 mt-4">Фокус сместился с ключевых слов на семантическую релевантность</h4>
              <p>
                Если в 2024–2025 GEO строился вокруг «подставь ключевое слово в FAQ-блок», то к 2026 приоритетом стала
                <b>семантическая релевантность</b> — насколько глубоко и всесторонне контент раскрывает тему.
                Нейросети научились объединять информацию из разных источников и отдавать предпочтение тем,
                которые покрывают тему целостно, а не отдельные её фрагменты.
              </p>

              <h4 className="font-semibold text-slate-900 mt-4">AI-поиск монетизируется</h4>
              <p>
                OpenAI и Google начали встраивать рекламу в AI-ответы. ChatGPT Search показывает спонсированные
                результаты рядом с органическими. Google AI Overviews тестирует рекламные блоки внутри сводок.
                Это значит, что органическое цитирование бренда станет ещё более ценным — места в ответах
                становится меньше, конкуренция выше.
              </p>

              <h4 className="font-semibold text-slate-900 mt-4">Терминология устоялась</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li><b>GEO</b> (Generative Engine Optimization) — основной термин для практики продвижения в AI-ответах.</li>
                <li><b>AEO</b> (Answer Engine Optimization) — подмножество GEO, фокус на прямые короткие ответы.</li>
                <li><b>LLMO</b> (Large Language Model Optimization) — академический термин; в практике используется редко.</li>
                <li><b>AIO</b> (Artificial Intelligence Optimization) — устаревший термин, практически вытеснен GEO.</li>
              </ul>
              <p>
                <em>Источник: Wikipedia, Generative Engine Optimization, июнь 2026; Google Search Central,
                «Optimizing your website for generative AI features», 2026.</em>
              </p>
            </Section>

            <Section id="plan" title="План на 30/60/90 дней" icon="Calendar">
              <h4 className="font-semibold text-slate-900">Дни 1–7</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Завести бренд + 3–4 конкурента.</li>
                <li>Добавить 10–15 запросов (см. шаблоны выше).</li>
                <li>Запустить «Опросить все», получить базовые цифры.</li>
                <li>Включить автоопрос раз в 24 часа в «Настройках».</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Дни 7–30</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>По данным «Покрытия запросов» определить 3 запроса, где вас нет.</li>
                <li>Сгенерировать или прикрепить 3 FAQ-статьи (по чек-листу AEO).</li>
                <li>Опубликовать каждую на сайте + vc.ru/Habr/Дзен (одна статья — 2–3 площадки).</li>
                <li>Записать URL в «Публикации», запустить проверку.</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Дни 30–60</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Снять контрольный SOV. Сравнить с базовым.</li>
                <li>Добавить 10 новых запросов из логов поддержки.</li>
                <li>Создать ещё 3 статьи. Обновить старые с ссылками на новые.</li>
                <li>Расширить FAQ до 20 пар на сайте.</li>
              </ul>
              <h4 className="font-semibold text-slate-900 mt-4">Дни 60–90</h4>
              <ul className="list-disc pl-6 space-y-1">
                <li>Перевести лучшие материалы в видео (Дзен/YouTube) и подкасты.</li>
                <li>Получить упоминание в отраслевом СМИ (как эксперт-комментатор).</li>
                <li>Цель: SOV ≥ 15%, покрытие запросов ≥ 50%, тональность ≥ 60% позитива.</li>
              </ul>
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm mt-4">
                ✅ <b>Готовы стартовать?</b> Перейдите в{' '}
                <Link className="text-emerald-700 underline font-medium" to="/geo/brands">«Бренды»</Link>{' '}
                и выполните шаг 1.
              </div>
            </Section>

            <div className="pt-6 border-t flex flex-wrap gap-3">
              <Link to="/geo">
                <Button variant="outline">
                  <Icon name="ArrowLeft" size={16} className="mr-2" />
                  На дашборд
                </Button>
              </Link>
              <Link to="/geo/queries">
                <Button>
                  <Icon name="Search" size={16} className="mr-2" />
                  Перейти к запросам
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </div>
  );
}

function Section({
  id,
  title,
  icon,
  children,
}: {
  id: string;
  title: string;
  icon: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="scroll-mt-6">
      <div className="flex items-center gap-3 mb-4">
        <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
          <Icon name={icon} size={20} />
        </div>
        <h2 className="text-xl md:text-2xl font-bold text-slate-900">{title}</h2>
      </div>
      <div className="space-y-3">{children}</div>
    </section>
  );
}