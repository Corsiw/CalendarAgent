# Интенсив по AI-агентам (ВШЭ, 2026)

Материалы курса и стартовый набор для практики: вы собираете ассистента по расписанию
на LangGraph и учитесь быть пользователем агента.

## С чего начать

1. Прочитайте лекцию **[`lectures/L2_article.md`](lectures/L2_article.md)** — пошагово
   собираем первого агента и общаемся с ним в чате.
2. Постановка задания и критерии — **[`lectures/hw1_brief.md`](lectures/hw1_brief.md)**.
3. Карта агентного стека (для кругозора) — **[`lectures/landscape.md`](lectures/landscape.md)**.
4. Код и подробная инструкция — в **[`starter_kit/`](starter_kit/)** (см. `starter_kit/README.md`).

## Быстрый старт

```bash
cd starter_kit
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # AGENT_API_KEY + AGENT_FOLDER_ID (Yandex Cloud AI Studio)
# написать agent.py (make_graph), затем:
python selfcheck.py
langgraph dev               # + Agent Chat UI — чат и траектория вживую
```

Ваш `agent.py` — единственный файл, который вы пишете. Общий код (модель, инструменты,
MCP-сервер) менять нельзя. `.env` не коммитить.
