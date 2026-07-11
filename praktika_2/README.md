# ДЗ2 — Eval вашего агента

## Задание

Постройте eval-пайплайн для агента из ДЗ1: корзина задач, harness, graders, LLM-судья с
калибровкой. Прогоните eval, найдите слабые места, **осознанно** улучшите агента и
покажите before/after в числах.

- Агент — тот же, что в ДЗ1: **`agent_lib/agent.py`** (принцип «тот же агент, что в проде»).
- Eval-код — в [`../eval_lib/`](../eval_lib/); дублирования инфраструктуры агента нет.
- Лекция — [`../lectures/lekciya-03-eval.md`](../lectures/lekciya-03-eval.md).

## Что делаете

1. Заполняете TODO в `eval_lib/eval/tasks.py` — корзина **>=12** задач, **>=2** двусторонних.
2. Доводите `eval_lib/eval/judge.py`: v2 (rubric) → v3 (per-criterion + CoT) → v4 (few-shot).
3. Размечаете **>=15** траекторий в `eval_lib/eval/human_labels.json`.
4. По провалам улучшаете `agent_lib/agent.py`; фиксируете метрики до/после.
5. Пишете отчёт `praktika_2/writeup.md`.

Запуск eval:

```bash
cd eval_lib
python run_eval.py --no-judge   # state/policy graders
python run_eval.py              # + LLM-судья
```

Подробности — [`../eval_lib/README.md`](../eval_lib/README.md).

## Что сдаёте

| Артефакт | Путь |
|---|---|
| Агент (улучшенный после eval) | `agent_lib/agent.py` |
| Корзина задач | `eval_lib/eval/tasks.py` |
| LLM-судья | `eval_lib/eval/judge.py` |
| Human labels | `eval_lib/eval/human_labels.json` |
| Отчёт | `praktika_2/writeup.md` |

**Не коммитьте** `.env`, `.venv/`, `.eval_state.json`, `.eval_calls.jsonl`.

## Definition of Done

- [ ] `cd eval_lib && python run_eval.py --no-judge` отрабатывает с вашим агентом.
- [ ] Корзина >=12 задач, сбалансирована; >=2 двусторонних (правильно — не действовать/уточнить).
- [ ] state-grader + policy-grader; в отчёте PASS/WARN/FAIL.
- [ ] >=1 диалоговая задача через Iron User (multi-turn).
- [ ] Судья v4; **overall Cohen's κ > 0.6** на >=15 human labels.
- [ ] Прогон **k>=3**, посчитан **pass^k**.
- [ ] >=1 улучшение агента по провалам; before/after (pass^k, κ, PASS-rate).
- [ ] `writeup.md`: корзина и почему такая; κ по версиям судьи; топ-провалы; что поправили;
      before/after; что бы улучшили дальше.
