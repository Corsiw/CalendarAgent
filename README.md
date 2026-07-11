# Интенсив по AI-агентам (ВШЭ, 2026)

Материалы курса и стартовый набор для практики: вы собираете ассистента по расписанию
на LangGraph и учитесь быть пользователем агента.

## С чего начать

1. Теория — **[`lectures/lekciya-01-vvedenie.md`](lectures/lekciya-01-vvedenie.md)** (что такое
   агент, из чего состоит, как устроена практика).
2. Практика — **[`lectures/lekciya-02-pervyj-agent.md`](lectures/lekciya-02-pervyj-agent.md)**:
   пошагово собираем первого агента, общаемся с ним в чате; там же — что сдать и как понять,
   что готово.
3. Оценка агентов — **[`lectures/lekciya-03-eval.md`](lectures/lekciya-03-eval.md)**: как понять,
   что агент реально работает (корзина задач, harness, критерии, grading, LLM-судья).
4. Карта агентного стека (кругозор) — **[`lectures/karta-steka.md`](lectures/karta-steka.md)**.
5. ДЗ1 — код и подробная инструкция: **[`praktika_1/`](praktika_1/)** (`praktika_1/README.md`).
6. ДЗ2 (eval вашего агента) — **[`praktika_2/`](praktika_2/)** (`praktika_2/README.md`).

Учебная неделя в mock-календаре фиксирована: **13–17 июля 2026** (пн–пт). Все сценарии и
eval используют только эти даты.

## Быстрый старт

```bash
cd praktika_1
python3.11 -m venv .venv
source .venv/bin/activate.fish   # fish; в bash/zsh: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # AGENT_API_KEY + AGENT_FOLDER_ID (aistudio.yandex.ru)
# написать agent.py (make_graph), затем:
python selfcheck.py
langgraph dev               # + Agent Chat UI — чат и траектория вживую
```

Ваш `agent.py` — единственный файл, который вы пишете. Общий код (модель, инструменты,
MCP-сервер) менять нельзя. `.env` не коммитить.
