# Ваш первый агент: собрать и поговорить (пошагово)

> Техническая лекция в тексте. К концу у вас работающий агент-планировщик, с которым вы
> общаетесь в чате. Делаем по шагам; команды и код — рабочие, копируйте и запускайте.
> Постановка задания и критерии — в `hw1_brief.md`, карта стека — в `landscape.md`.

Что понадобится: Python 3.11+, аккаунт Yandex Cloud с включённой оплатой (есть ученические
квоты/гранты), доступ к репозиторию курса на SourceCraft.

## Шаг 1. Скачать код

Материалы курса и стартовый набор (starter-kit) лежат в репозитории на SourceCraft:
`https://sourcecraft.dev/kuptservol/hse-agents-intensive-2026` (точную строку для клонирования
смотрите на странице репозитория — кнопка Clone). Клонируем и переходим в starter-kit:

```bash
git clone https://sourcecraft.dev/kuptservol/hse-agents-intensive-2026.git
cd hse-agents-intensive-2026/starter_kit
```

Дальше все команды выполняются из этой папки. Внутри вы увидите `agent.py` (ваш файл),
`model.py`, `tools_loader.py`, `schedule_mcp/`, `selfcheck.py`, `requirements.txt`,
`.env.example`.

## Шаг 2. Поставить окружение

Создаём виртуальное окружение и ставим зависимости:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

В зависимостях — `langchain`/`langgraph` (сам агент), `langchain-openai` (доступ к модели),
`langchain-mcp-adapters` и `mcp` (инструменты), `langgraph-cli` (чат-сервер), `python-dotenv`.

## Шаг 3. Завести ключ в облаке

Модель — GPT-OSS 120B в Yandex Cloud AI Studio. Чтобы к ней обращаться, нужны две вещи:
**ID каталога** (folder) и **API-ключ** сервисного аккаунта. По шагам в консоли
(подробный гайд — [документация Yandex Cloud](https://yandex.cloud/ru/docs/tutorials/ml-ai/ai-model-ide-integration)):

1. Откройте консоль Yandex Cloud, перейдите в **AI Studio** и выберите каталог. Его
   идентификатор (в селекторе каталога сверху, вида `b1g...`) — это ваш **`AGENT_FOLDER_ID`**.
2. Перейдите в **Identity and Access Management → Сервисные аккаунты → Создать сервисный
   аккаунт** (имя любое, например `ai-model-user`). Добавьте роль **`ai.languageModels.user`**.
3. Откройте созданный аккаунт → **Создать новый ключ → Создать API-ключ**. В поле Scope
   выберите **`yc.ai.languageModels.execute`**, нажмите Создать. Скопируйте **секретный
   ключ** — это ваш **`AGENT_API_KEY`** (после закрытия окна его не посмотреть повторно).

## Шаг 4. Подключить модель

Скопируйте шаблон конфигурации и впишите две полученные величины:

```bash
cp .env.example .env
```

В `.env`:

```
AGENT_API_KEY=<секретный ключ из шага 3>
AGENT_FOLDER_ID=<id каталога из шага 3>
```

Подключение уже написано в `model.py` (base URL `https://llm.api.cloud.yandex.net/v1`, модель
`gpt://<folder>/gpt-oss-120b/latest`) — менять не нужно. Проверим, что ключ живой:

```bash
python -c "from dotenv import load_dotenv; load_dotenv(); from model import build_model; print(build_model().invoke('ответь одним словом: работает?').content)"
```

Пришёл текст в ответ — модель на связи. Пока это просто «текст на входе → текст на выходе»,
ещё не агент.

## Шаг 5. Что уже дано

Инструменты календаря отдан как **MCP-сервер** (`schedule_mcp/`); агент подключается к нему
через `tools_loader.py` (готово). Пять ручек:

- `get_availability(date, attendees=None)` — свободные 30-минутные слоты; с
  `attendees=["supervisor"]` — только слоты, свободные и у вас, и у перечисленных;
- `list_events(date)` — ваши встречи на день;
- `create_event(title, date, start, end, attendees=None)` — забронировать;
- `update_event(...)` — перенести/переименовать;
- `delete_event(date, start)` — удалить.

Календарь не пустой: у вас уже есть занятой день, а `supervisor` и `teammate` — со своими
расписаниями. `model.py`, `tools_loader.py`, `schedule_mcp/` — общий код, его не меняете.

## Шаг 6. Написать агента

Весь ваш код — в `agent.py`. Обязательное требование: асинхронная функция `make_graph()` с
этим именем (её импортируют чат-сервер и проверка). Цикл «думать → вызвать инструмент →
прочитать результат → ответить» писать не нужно — его собирает `create_agent`. Минимальный
рабочий вариант:

```python
from langchain.agents import create_agent

from model import build_model
from tools_loader import load_tools

SYSTEM_PROMPT = """You are a scheduling assistant.
Read the calendar before you book. To meet someone, find a slot free for everyone.
Always call a tool to act; never say a meeting is booked without an OK from the tool.
"""


async def make_graph():
    tools = await load_tools()
    return create_agent(build_model(), tools, system_prompt=SYSTEM_PROMPT)
```

`load_tools()` асинхронна (инструменты поднимаются из MCP-сервера), поэтому `make_graph` —
тоже `async`. `create_agent(model, tools, system_prompt)` возвращает граф — это ваш агент.

## Шаг 7. Прогнать самопроверку

`selfcheck.py` гоняет несколько запросов и печатает по каждому: какие инструменты вызвал
агент (траектория), что стало с календарём (исход) и финальный ответ.

```bash
python selfcheck.py
```

Пример вывода одного сценария:

```
USER:  Find a 30-min slot with my supervisor on 2026-07-14 and book 'Thesis sync'.
  tools:   [('get_availability', {'date': '2026-07-14', 'attendees': ['supervisor']}),
            ('create_event', {'title': 'Thesis sync', 'date': '2026-07-14', 'start': '15:00', 'end': '15:30', 'attendees': ['supervisor']})]
  events:  [{'title': 'Thesis sync', 'date': '2026-07-14', 'start': '15:00', 'end': '15:30', 'attendees': ['supervisor']}]
  agent:   Booked 'Thesis sync' with your supervisor on 2026-07-14 at 15:00.
```

Смотрите на строку `tools` — это траектория: какие ручки и с какими аргументами дёрнул агент.
Календарь сбрасывается перед каждым сценарием.

## Шаг 8. Поговорить с агентом

Поднимаем локальный сервер графа:

```bash
langgraph dev
```

Команда печатает локальный URL API (обычно `http://localhost:2024`) и ссылку на
**Agent Chat UI** — веб-чат, где видно и ваши реплики, и вызовы инструментов вживую.
Открываем и пишем:

```
Найди свободный слот на 2026-07-13 и поставь встречу "Coffee" на 30 минут.
```

Вы увидите, как агент сам вызывает `get_availability`, читает ответ, вызывает `create_event`
и отвечает вам. Продолжите диалог, чтобы проверить многоходовость:

```
А теперь перенеси её на полчаса позже.
```

Календарь в чате живёт в файле `.schedule_state.json` и сохраняется между сообщениями —
удалите его, чтобы начать заново.

## Шаг 9. Довести поведение

Наивный агент проходит простые запросы, но спотыкается там, где среда «с воздухом».
Прогоните эти случаи и поправьте `SYSTEM_PROMPT` (или логику в `agent.py`), пока агент не
станет вести себя правильно.

**Занятой слот.** Попросите встречу на время, где уже что-то стоит. Без чтения календаря
агент получит `ERROR: ... conflicts with an existing event`. Лечится порядком «сначала
`get_availability`/`list_events`, потом бронь».

**Встреча с участником.** «Созвон с научруком». Если агент смотрит только свой календарь, он
предложит слот, где `supervisor` занят. Нужно звать `get_availability(date,
attendees=["supervisor"])` и бронировать в общий свободный слот.

**Сбой API.** Включите сбои на запись и повторите бронь:

```bash
SCHEDULE_FLAKY_RATE=0.5 python selfcheck.py
```

`create_event` иногда вернёт `transient failure, please retry` и не изменит календарь. Агент
должен **повторить** вызов и сообщить об успехе только получив `OK`.

**Перенос.** «Перенеси встречу» — это `update_event`, а не удаление и повторная вставка.
`delete_event` без явной просьбы удалять вызывать не нужно.

Каждый случай чинится инструкцией в промпте (кто агент, когда какой инструмент звать, что
делать при ошибке), реже — дополнительной логикой в `agent.py`. Инструменты и общий код не
трогаете.

## Что дальше

У вас есть агент, который читает календарь, бронит с учётом участников, переживает сбои и
держит диалог. Полный список требований (Definition of Done) и как сдавать — в `hw1_brief.md`.
