# ДЗ2 — Eval вашего агента по расписанию

Постройте eval-пайплайн для агента из ДЗ1, найдите по нему слабые места и осознанно
улучшите агента (before/after в числах). Каркас дан; заполняете помеченные `TODO`.

Агент здесь не пишется заново — берётся из `praktika_1` (ваш агент из ДЗ1). Заполненный
образец пайплайна разбирается на лекции; корзину и рубрику судьи делайте под своего агента.

## С чего начать

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # AGENT_API_KEY, AGENT_FOLDER_ID (AI Studio)
# скопируйте своего агента из ДЗ1 (praktika_1):
cp ../praktika_1/agent.py agent.py

python run_eval.py --no-judge   # прогнать корзину, посмотреть state/policy graders
python run_eval.py              # + LLM-судья (пока только v1)
```

## Что дано (не трогаете)

- `eval/runner.py` — харнесс: reset среды, single/multi-turn прогон, k повторов, outcome+trajectory.
- `eval/iron_user.py` — LLM-симулятор пользователя для диалоговых задач.
- `eval/graders.py` — state-grader (outcome, must-pass) + policy-grader + хелперы + combined-вердикт.
- `eval/judge.py` — метрики (Cohen's κ, quality score), разбор ответа, наивный судья v1.
- `run_eval.py`, общий код (`model.py`, `tools_loader.py`, `schedule_mcp/`, `fixtures/`).

## Что делаете вы (TODO)

- `agent.py` — вставить своего агента из ДЗ1.
- `eval/tasks.py` — корзина: **>=12 задач**, из них **>=2 двусторонних** (правильно — не действовать/уточнить).
- `eval/judge.py` — довести судью **v2 (rubric) -> v3 (per-criterion + CoT) -> v4 (few-shot)**, по одному изменению за раз.
- `eval/human_labels.json` — **>=15** ручных оценок для калибровки судьи.
- `writeup.md` — короткий отчёт (см. ниже).

## Definition of Done

- [ ] `agent.py` — ваш агент из ДЗ1, `python run_eval.py --no-judge` отрабатывает.
- [ ] Корзина >=12 задач, сбалансирована по категориям/сложности, >=2 двусторонних.
- [ ] state-grader (outcome) + policy-grader работают; в отчёте есть PASS/WARN/FAIL.
- [ ] >=1 диалоговая задача проходит через Iron User (multi-turn).
- [ ] Судья доведён до v4; калибровка по >=15 human labels, **overall Cohen's κ > 0.6**.
- [ ] Прогон в **k>=3** повторов, посчитан **pass^k** (стабильность).
- [ ] По найденным провалам сделано >=1 улучшение агента; показан before/after (pass^k, κ, PASS-rate).
- [ ] `writeup.md`: корзина и почему такая; таблица κ по версиям судьи; топ-провалы агента;
      что и почему поправили; before/after; что бы улучшили дальше.

## Подсказки по календарю (фиксированная учебная неделя)

`AGENT_NOW=2026-07-13` (понедельник). Данные — в `fixtures/course_week.json`.
Смотрите его перед написанием `check`: какие события есть, какие слоты свободны.
