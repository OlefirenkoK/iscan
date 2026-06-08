# iscan — проверка документов для KYC

Сервис принимает фото документов (паспорт, ID-карта, водительские права) и:

1. **Проверяет на подделку** — реальное это фото или фейк (AI-генерация, фотошоп, пересъём с экрана);
2. **Извлекает данные** — ФИО, номер документа и другие поля (настраивается под каждую страну и тип документа).

Внутри используется ИИ (OpenAI / Google Gemini). Результат каждой проверки сохраняется в базе и виден в простом веб-интерфейсе.

---

## 🚀 Быстрый старт (5 шагов)

> Инструкция для macOS. Все команды вводятся в приложении **«Терминал»**
> (Programs → Utilities → Terminal, или ⌘+Пробел → «Терминал»).

### Шаг 1. Установить вспомогательные программы

Скопируйте и вставьте в Терминал по одной строке (нажимая Enter после каждой).

Если у вас ещё нет **Homebrew** (менеджер программ для Mac):

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Затем установить **uv** (запускает проект) и **MongoDB** (база данных):

```bash
brew install uv
brew install mongodb-community
```

### Шаг 2. Запустить базу данных MongoDB

```bash
brew services start mongodb-community
```

Эту команду нужно выполнить один раз — дальше база будет запускаться автоматически.
Проверить, что база работает:

```bash
brew services list
```

Напротив `mongodb-community` должно быть написано **started**.

### Шаг 3. Перейти в папку проекта

```bash
cd /Users/flash/dev/pets/iscan
```

### Шаг 4. Создать файл настроек

Скопируйте файл-образец настроек:

```bash
cp .env.example .env
```

Теперь откройте файл `.env` (например, командой `open -e .env`) и впишите хотя бы один
ключ от ИИ — **OpenAI** или **Google** (см. таблицу ниже, откуда их взять).

> 💡 **Хотите просто посмотреть, как всё работает, без ключей?**
> В файле `.env` поставьте `ISCAN_USE_MOCK=true` — сервис будет выдавать «понарошку»
> заполненные результаты, не обращаясь к платному ИИ. Удобно для первого знакомства.

### Шаг 5. Запустить сервис

```bash
uv run python main.py
```

При первом запуске `uv` сам скачает всё необходимое (1–2 минуты).
Когда увидите строку вида `Uvicorn running on http://0.0.0.0:8000` — сервис готов.

Откройте в браузере: **http://localhost:8000**

Чтобы остановить сервис — вернитесь в Терминал и нажмите **Ctrl + C**.

---

## 🖥 Как пользоваться

1. Откройте **http://localhost:8000**
2. Выберите **тип документа** (passport / id_card / driver_license).
3. **Страна** — необязательно. Если оставить пустым, ИИ определит её сам.
4. Прикрепите **одно или несколько фото** (можно обе стороны документа), до 10 МБ каждое.
5. Нажмите **Verify**. Откроется страница результата — она сама обновляется,
   пока идёт проверка (обычно несколько секунд).
6. На странице результата будет:
   - **Anti-fraud** — вердикт (`approve` / `review` / `reject` / `retake`) и оценка;
   - **Extracted data** — извлечённые поля документа;
   - **AI calls** — что именно запрашивалось у ИИ (для отладки).

### Что означают вердикты

| Вердикт | Что значит |
|---|---|
| `approve` | Документ выглядит настоящим — можно принять. |
| `review` | Сомнительно — нужна ручная проверка человеком. |
| `reject` | Похоже на подделку — отклонить. |
| `retake` | Плохое качество фото (блики/размытие) — попросить переснять. |

---

## ⚙️ Переменные окружения (файл `.env`)

Все настройки лежат в файле `.env`. Менять нужно только то, что хотите изменить —
остальное можно оставить как есть.

| Переменная | Зачем нужна | Значение по умолчанию |
|---|---|---|
| `ISCAN_MONGO_URI` | Адрес базы данных MongoDB | `mongodb://localhost:27017` |
| `ISCAN_MONGO_DB` | Имя базы данных | `iscan` |
| `ISCAN_OPENAI_API_KEY` | Ключ OpenAI ([получить тут](https://platform.openai.com/api-keys)) | пусто |
| `ISCAN_OPENAI_MODEL` | Какая модель OpenAI используется | `gpt-4o` |
| `ISCAN_GOOGLE_API_KEY` | Ключ Google Gemini ([получить тут](https://aistudio.google.com/app/apikey)) | пусто |
| `ISCAN_GEMINI_MODEL` | Какая модель Gemini используется | `gemini-1.5-flash` |
| `ISCAN_PROVIDER_ORDER` | Порядок ИИ-провайдеров (если первый недоступен — берётся следующий) | `openai,gemini` |
| `ISCAN_USE_MOCK` | `true` = работать без ключей, выдавать тестовые данные | `false` |
| `ISCAN_APPROVE_THRESHOLD` | Порог оценки для вердикта «принять» | `0.8` |
| `ISCAN_REVIEW_THRESHOLD` | Порог оценки для «ручной проверки» | `0.7` |
| `ISCAN_POLL_INTERVAL_SECONDS` | Как часто фоновый обработчик берёт новые задачи (сек) | `3` |
| `ISCAN_SEED_TEMPLATES` | Создать демо-шаблоны (паспорт Украины/Бразилии) при старте | `true` |

### Пример заполненного `.env`

```dotenv
# База данных
ISCAN_MONGO_URI=mongodb://localhost:27017
ISCAN_MONGO_DB=iscan

# Достаточно одного ключа. Вставьте свой.
ISCAN_OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxxxxxxxxxx
ISCAN_OPENAI_MODEL=gpt-4o

# Google можно не заполнять, если используете OpenAI
ISCAN_GOOGLE_API_KEY=
ISCAN_GEMINI_MODEL=gemini-1.5-flash

ISCAN_PROVIDER_ORDER=openai,gemini

# false = работать с настоящим ИИ; true = тестовый режим без ключей
ISCAN_USE_MOCK=false

ISCAN_APPROVE_THRESHOLD=0.8
ISCAN_REVIEW_THRESHOLD=0.7
ISCAN_POLL_INTERVAL_SECONDS=3
ISCAN_SEED_TEMPLATES=true
```

---

## 🆘 Если что-то пошло не так

**«command not found: uv» / «brew»**
Программа не установилась. Вернитесь к Шагу 1 и выполните установку ещё раз.

**Сервис ругается, что не может подключиться к базе**
MongoDB не запущена. Выполните:
```bash
brew services start mongodb-community
```

**«Address already in use» / порт 8000 занят**
Сервис уже запущен в другом окне, либо порт занят другой программой.
Закройте лишнее окно Терминала или запустите на другом порту:
```bash
uv run uvicorn iscan.app:app --port 8001
```
(тогда открывайте `http://localhost:8001`)

**Проверка падает с ошибкой про ИИ / «No AI providers configured»**
В файле `.env` не вписан ни один ключ и `ISCAN_USE_MOCK=false`.
Впишите ключ OpenAI или Google, либо поставьте `ISCAN_USE_MOCK=true` для теста.

**Хочу полностью очистить данные**
Все проверки и шаблоны лежат в базе `iscan`. Их можно удалить — при следующем
запуске демо-шаблоны создадутся заново.

---

## 🔧 Для разработчиков

- **Стек:** Python 3.12+, FastAPI, MongoDB (Motor для запросов, Beanie 2 для схемы/индексов,
  GridFS для файлов), Pydantic, APScheduler (фоновая обработка), httpx (вызовы ИИ).
- **Запуск с авто-перезагрузкой при правках кода:**
  ```bash
  uv run uvicorn iscan.app:app --reload
  ```
- **API-документация (Swagger):** http://localhost:8000/docs
- **Проверка здоровья сервиса:** http://localhost:8000/health

### Основные эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| `POST` | `/api/jobs` | Создать проверку (multipart: `doc_type`, `country?`, `files`) |
| `GET` | `/api/jobs/{id}` | Получить результат проверки |
| `GET` | `/api/jobs` | Список последних проверок |
| `GET` | `/api/templates` | Список шаблонов извлечения |
| `PUT` | `/api/templates` | Создать/обновить шаблон `(country, doc_type)` |

### Как добавить новый документ (страна + тип)

Шаблон описывает, какие поля извлекать и каким промптом. Пример — добавить паспорт Германии:

```bash
curl -X PUT http://localhost:8000/api/templates \
  -H "Content-Type: application/json" \
  -d '{
    "country": "DE",
    "doc_type": "passport",
    "prompt": "This is a German passport. Extract the holder name and passport number.",
    "fields": [
      {"name": "first_name", "type": "string"},
      {"name": "last_name",  "type": "string"},
      {"name": "number",     "type": "string"},
      {"name": "date_issue", "type": "date"}
    ]
  }'
```

При повторном `PUT` для той же пары `(country, doc_type)` версия шаблона
автоматически увеличивается — это видно в результатах извлечения (`prompt_version`).

### Структура проекта

```
iscan/
  app.py              — приложение FastAPI, запуск базы и фонового обработчика
  core/               — конфигурация и подключение к базе
  models/             — структуры данных (документы и шаблоны)
  providers/          — интеграция с OpenAI / Gemini (+ тестовый mock, fallback)
  prompts/            — тексты промптов и демо-шаблоны
  repositories/       — работа с базой (Motor) и GridFS
  services/           — логика: проверка на фейк, извлечение данных, оркестрация
  api/                — HTTP-эндпоинты и веб-интерфейс
```
