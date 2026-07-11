# Интенсив по AI-агентам (ВШЭ, 2026)

Материалы курса: вы собираете ассистента по расписанию на LangGraph и учитесь оценивать
агентов (eval).

## Структура репозитория

| Папка | Что это |
|---|---|
| [`lectures/`](lectures/) | Лекции (теория) |
| [`agent_lib/`](agent_lib/) | Код агента и инфраструктура (MCP, модель, `agent.py`) |
| [`eval_lib/`](eval_lib/) | Eval-пайплайн (harness, graders, судья) |
| [`praktika_1/`](praktika_1/) | **ДЗ1** — задание и что сдать |
| [`praktika_2/`](praktika_2/) | **ДЗ2** — задание и что сдать |

## С чего начать

1. Теория — [`lectures/lekciya-01-vvedenie.md`](lectures/lekciya-01-vvedenie.md)
2. Практика ДЗ1 — [`lectures/lekciya-02-pervyj-agent.md`](lectures/lekciya-02-pervyj-agent.md) +
   [`praktika_1/README.md`](praktika_1/README.md)
3. Eval — [`lectures/lekciya-03-eval.md`](lectures/lekciya-03-eval.md) +
   [`praktika_2/README.md`](praktika_2/README.md)
4. Кругозор — [`lectures/karta-steka.md`](lectures/karta-steka.md)

Учебная неделя в mock-календаре: **13–17 июля 2026** (пн–пт).

## Быстрый старт (ДЗ1)

```bash
cd agent_lib
python3.11 -m venv .venv
source .venv/bin/activate          # bash/zsh
pip install -r requirements.txt
cp .env.example .env               # AGENT_API_KEY + AGENT_FOLDER_ID
# заполнить agent.py, затем:
python selfcheck.py
langgraph dev
```

Подробнее — [`agent_lib/README.md`](agent_lib/README.md).

Ваш `agent_lib/agent.py` — главный файл, который вы пишете. `.env` не коммитить.
