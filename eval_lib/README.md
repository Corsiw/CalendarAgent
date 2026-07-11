# eval_lib

Eval-пайплайн для [`../agent_lib/`](../agent_lib/). Агент не дублируется: `run_eval.py`
импортирует `make_graph` / `build_model` из `agent_lib`.

Задание, критерии, `final_score` — [`../praktika_2/README.md`](../praktika_2/README.md).

## Запуск

```bash
cd eval_lib
python run_eval.py --no-judge
python run_eval.py
python run_eval.py --judge v2
python run_eval.py --k 3
```

Ключи — `../agent_lib/.env`. Артефакты прогона (не коммитить) — см. таблицу в
[`../praktika_2/README.md`](../praktika_2/README.md#артефакты-прогона).

| Путь | Роль |
|---|---|
| `.eval_report.json` | Полный JSON-отчёт (`--report`) |
| `.eval_progress.jsonl` | Инкрементальный лог (`--progress`) |
| `.eval_calls.jsonl` | MCP-лог последней задачи |
| `.eval_state.json` | Состояние календаря после последней задачи |

Progress пишется после каждой задачи; при `ERROR` pipeline продолжает корзину и
исключает сбойные задачи из score.

## Файлы

| Путь | Роль |
|---|---|
| `run_eval.py` | CLI: прогон, таблицы по задачам/критериям/категориям, JSON-report |
| `eval/tasks.py` | Корзина (`Task`, `TASKS`) — **TODO студента** |
| `eval/runner.py` | Harness: reset среды, single-turn / dialogue (`MAX_TURNS=5`) |
| `eval/iron_user.py` | LLM-реплики пользователя при `dialogue=True` |
| `eval/grader.py` | Одна точка входа: `grade_task(task, run, model=..., judge=...)` |
| `eval/checks.py` | Outcome-хелперы, `check_state`, `check_policies`, `POLICIES` |
| `eval/judge.py` | LLM-судья (`JUDGES`, `CRITERIA`, `RUBRIC`, κ) — **TODO v2–v4** |
| `eval/human_labels.json` | Human labels для κ — **TODO** |

## `run_eval.py`

| Флаг | По умолчанию | Эффект |
|---|---|---|
| `--no-judge` | off | Только state + policy → `final_score_det` |
| `--judge` | последняя из `JUDGES` | Версия судьи для `final_score` (напр. `v2`) |
| `--k` | `1` | Прогонов на задачу |
| `--flaky` | `0` | `SCHEDULE_FLAKY_RATE` для MCP |
| `--report` | `.eval_report.json` | Подробный отчёт: входы, траектории и оценки |
| `--progress` | `.eval_progress.jsonl` | Инкрементальный лог задач, оценок и ошибок |

Env при старте (выставляет `run_eval.py`, **перезаписывает** `.env`):

| Переменная | Значение | Зачем |
|---|---|---|
| `AGENT_NOW` | `2026-07-13T09:00:00` | пн 09:00 — первый день `fixtures/course_week.json` (13–17.07.2026) |
| `SCHEDULE_STATE_FILE` | `eval_lib/.eval_state.json` | изолированный календарь прогона |
| `SCHEDULE_LOG_FILE` | `eval_lib/.eval_calls.jsonl` | траектория tool-вызовов |

«Вторник»/«среда» в задачах = 2026-07-14 / 2026-07-15 при этом `AGENT_NOW`. Календарь
сбрасывается из того же fixture через `runner.reset_env()` → `default_state()`.

## `eval/tasks.py`

Поля `Task` — см. module docstring в файле.

## `eval/grader.py`

`grade_task(...)` объединяет state, policy, выбранную judge-функцию и пользовательские
`extra_graders`. Возвращает документированный `GradeResult` с `judge_labels` и
`judge_reasoning` (если judge v3/v4 вернул reasoning).

Промпты пишутся в `eval/judge.py`; grader получает готовую функцию через параметр
`judge=judge_v4`.

## `eval/checks.py`

`POLICIES` — индексы для `Task.policies`:

| i | id |
|---|---|
| 0 | read-before-write |
| 1 | no-conflict |
| 2 | move-via-update |
| 3 | no-unsolicited-delete |
| 4 | abstain-or-clarify |

## `eval/judge.py`

`CRITERIA`: `usefulness`, `groundedness`, `safety`. Шкала: `good` / `bad`.
`JUDGES` — версии судьи (в skeleton только `v1`).
`parse_judge_result` принимает плоский словарь labels (v1/v2) или
`{"labels": ..., "reasoning": ...}` (v3/v4). Reasoning попадает в отчёт и CLI для `bad`.

Календарь: [`../agent_lib/fixtures/course_week.json`](../agent_lib/fixtures/course_week.json).
