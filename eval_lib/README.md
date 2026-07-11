# eval_lib — eval-пайплайн

Harness и graders для оценки агента из [`../agent_lib/`](../agent_lib/). Инфраструктура
агента (MCP, модель, fixtures) **не дублируется** — eval импортирует `make_graph` и
`build_model` из `agent_lib`.

Задание и критерии сдачи — [`../praktika_2/README.md`](../praktika_2/README.md).

## Быстрый старт

```bash
# ключи — в agent_lib/.env (см. agent_lib/README.md)
cd eval_lib
python run_eval.py --no-judge   # state/policy graders
python run_eval.py              # + LLM-судья (v1, дальше — ваши v2..v4)
python run_eval.py --k 5        # больше прогонов -> точнее pass^k
```

## Что где

| Модуль | Этап лекции | Назначение |
|---|---|---|
| `eval/tasks.py` | Корзина | задачи: запрос + `check` на outcome (**TODO**) |
| `eval/runner.py` | Harness | reset среды, single/multi-turn, k прогонов |
| `eval/iron_user.py` | Iron User | LLM-симулятор пользователя |
| `eval/graders.py` | Grading | state (must-pass) + policy (should-pass) |
| `eval/judge.py` | LLM-as-Judge | судья v1 + метрики κ (**TODO**: v2..v4) |
| `eval/human_labels.json` | Калибровка | ваши human labels (**TODO**) |
| `run_eval.py` | Сведение | отчёт: pass^k, PASS/WARN/FAIL, κ |

## Что заполняете (TODO)

- `eval/tasks.py` — корзина >=12 задач (>=2 двусторонних).
- `eval/judge.py` — судья v2→v4, одно изменение за раз.
- `eval/human_labels.json` — >=15 ручных оценок.

Агент правите в **`../agent_lib/agent.py`** — eval гоняет именно его.

Календарь — та же фиксированная неделя, данные в `../agent_lib/fixtures/course_week.json`.
