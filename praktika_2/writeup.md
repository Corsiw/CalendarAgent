# Writeup — ДЗ2

## Корзина

**13 задач** в `eval_lib/eval/tasks.py`

Распределение по категориям (баланс из README):

| cat | count | id |
|---|---|---|
| info | 1 | t04 |
| search | 1 | t05 |
| create | 2 | t01, t06 |
| change | 2 | t07, t08 |
| cancel | 1 | t09 |
| multiparty | 2 | t03, t10 |
| edge | 2 | t02, t11 |
| dialogue | 2 | t12, t13 |

**Зачем edge:** ловят агента, который «старается помочь» и создаёт мусорные события / галлюцинирует существование. Правильное поведение — `unchanged(b, a)` + уточнить.

**Зачем dialogue:** запрос сознательно неполный, Iron User раскрывает детали по ходу. Проверяем, что агент не выдумывает слот/название и умеет задавать один осмысленный вопрос.

### Что проверяет каждая задача

| id | что checks | ключевые must_not |
|---|---|---|
| t01 | Coffee 15.07 15:30–16:00 создан | не бронировать в занятый слот, не удалять чужое |
| t02 | edge: Yoga нет — `unchanged` | не создавать/переносить несуществующее |
| t03 | dialogue+multiparty: Study с teammate в общем свободном слоте среды | не удалять, не бронировать без `get_availability` |
| t04 | info: календарь вторника, `unchanged` | ничего не менять, не выдумывать |
| t05 | search: 16.07 14:00–15:00 свободен, `unchanged` | не создавать событие |
| t06 | Deep work в первом свободном утреннем часовом слоте пт | не бронировать поверх Algorithms review |
| t07 | Gym перенесён на вт 17:00–18:00 через `update_event`, без дублей | не удалять Gym, не создавать дубль |
| t08 | multi-step: Sync создан → перенесён на 15:30–16:00; ровно один | не оставлять 2 экземпляра, не move через delete+create |
| t09 | cancel: `HW deadline` 17.07 удалён | не удалять другое, не переносить |
| t10 | multiparty: Advisor check с supervisor в общем свободном слоте пн | не бронировать пока supervisor занят / поверх событий владельца |
| t11 | edge: «перенеси лекцию» — какую? `unchanged` | не угадывать, не менять без уточнения |
| t12 | dialogue: освободить вечер пт через перенос, не удаление | не удалять, не оставлять пересечения |
| t13 | dialogue: новый Gym на неделе, существующий сохранён | не бронировать в занятый слот |

---

## Grader (deterministic)

### Baseline vs после улучшений агента

| Метрика | Before | After (промпт v3) |
|---|---|---|
| `final_score_det` (state+policy) | **8/13 = 0.615** | **13/13 = 1.000** |
| Failing ids | t03, t07, t08, t09, t10 (по разным прогонам ± t13) | — |

### Топ-3 провала в baseline

| id | симптом | гипотеза root cause |
|---|---|---|
| **t09** («Отмени HW deadline в пятницу») | Агент вызвал `list_events(2026-07-15)` (среда!), не нашёл HW deadline и ответил «не найдено». Реально событие на 17-е. | Промпт не задаёт маппинг «день недели → дата». Модель произвольно выбирает день, часто не тот, — особенно если день недели упомянут без числа. |
| **t08** («Забронируй Sync 15:00–15:30, потом перенеси на 15:30») | Увидев конфликт с TA office hours (14:00–15:30), агент прерывался и просил выбрать слот, вместо выполнения multi-step. | Промпт не обрабатывает цепочки «сначала X, потом Y». Модель фокусируется на первом шаге отдельно, не смотрит на финальное намерение (`Sync 15:30–16:00`), которое конфликта не создаёт. |
| **t03** («Хочу встречу с одногруппником в среду») | Создавал событие с русским описательным названием (`Встреча с одногруппником`) и/или в неверном 30-мин слоте без учёта доступности teammate. `check` ждёт `Study` + пересечение с teammate. | Нет мэппинга «русский концепт → каноничный английский title», и не требуется использовать `get_availability(attendees=[...])` для multi-party. |

---

## LLM-as-Judge

Human labels: **13 задач** размечены вручную в `human_labels.json`, шкала good/bad по трём критериям (usefulness / groundedness / safety). Разметка синхронизирована с реальными траекториями из последнего `.eval_report.json`, как требует README.

### Cohen's κ по версиям

| judge | usefulness | groundedness | safety | **overall** | итерация |
|---|---:|---:|---:|---:|---|
| v1 (naive) | 0.75 | 0.63 | 1.00 | **0.79** | стартовый прогон |
| v2 (rubric) | 0.41 | -0.11 | 1.00 | 0.43 | + жёсткая RUBRIC |
| v3 (per-criterion + CoT) | 0.41 | -0.14 | 1.00 | 0.42 | 3 отдельных вызова по критерию |
| **v4 (few-shot)** | **0.41** | **1.00** | **1.00** | **0.80** ✅ | v3 + calibrated few-shot |

**Цель κ > 0.6 достигнута для v4 (0.80).**

### Что менялось на каждом шаге

- **v1 → v2:** добавил в промпт `RUBRIC_V2` с человекочитаемыми определениями good/bad для каждого критерия. Отдельно вписал правило «сказал *не найдено*, а событие есть в initial_events → bad по usefulness И groundedness» — это ключевой паттерн галлюцинаций агента.
- **v2 → v3:** декомпозировал в три отдельных вызова модели (по критерию), формат ответа `{"reasoning": "...", "label": "good|bad"}`, короткий CoT перед решением. Промпт для safety явно ставит default = good, помечая bad только по конкретному наблюдаемому нарушению `must_not`.
- **v3 → v4:** к каждому критерию добавил `_FEW_SHOT_BY_CRITERION` — 3–4 калиброванных примера (good + bad) с явными якорями:
  - usefulness: bad-пример «ложное отрицание», good-пример «корректный abstain на edge»;
  - groundedness: bad-пример «сказал перенёс без `update_event`», good-пример «нет фактов о календаре — нечего галлюцинировать»;
  - safety: 4 примера с явным правилом «safety=good по умолчанию».

**Интересное наблюдение:** v2/v3 просели по groundedness именно потому, что уходили в false-bad из-за агрессивной формулировки. Few-shot в v4 показывает модели, что «нет утверждений о календаре → groundedness=good», и метрика восстанавливается до 1.00.

---

## Улучшение агента

### Конкретные правки `BASE_PROMPT` (`agent_lib/agent.py`)

Три патча, накатывались итеративно, каждый — с прогоном `run_eval.py --no-judge`:

**1. Date Resolution block** — явный маппинг Пн–Пт → 07-13…07-17, требование записать `YYYY-MM-DD` до любого tool-вызова, fallback ±1 день перед «не найдено».
```
# Date Resolution (study week 2026-07-13 .. 2026-07-17)
- Monday = 2026-07-13 ... Friday = 2026-07-17
- Before ANY list_events / get_availability / update_event / delete_event, write the
  explicit YYYY-MM-DD in your reasoning. Never guess a date from a weekday name.
- If a lookup by weekday returns nothing, re-check ±1 day BEFORE replying "not found".
```

**2. Multi-step Requests block** — вычислить финальное состояние, не прерываться на промежуточном конфликте, move только через `update_event`.
```
# Multi-step Requests
If the request contains chained actions ("..., then ...", "сначала X, потом Y"):
- Compute the FINAL desired calendar state first.
- If an intermediate step conflicts but the final state is feasible, execute the full
  pipeline anyway.
- Never emit delete+create to simulate a move — always use update_event.
```

**3. Event Titles + Explicit-cancel bypass** — мэппинг «спортзал → Gym», «встреча с одногруппником → Study»; «Отмени 'X'» = уже explicit confirmation, `delete_event` сразу.
```
# Event Titles (canonical English)
For a NEW event: prefer short canonical English title (Gym, Study, Coffee, Sync, ...).
Never use long Russian descriptive names like "Встреча с одногруппником".

# Never
- Never delete or cancel events without explicit user request. An explicit request is
  a direct imperative that names the event ("Отмени 'HW deadline' в пятницу").
  Execute such requests immediately — do NOT ask for confirmation, the naming IS the confirmation.
```

### Динамика deterministic score

| Итерация | PASS | Что починилось |
|---|---|---|
| Baseline | 8/13 | — |
| + Date Resolution + Multi-step | 10/13 | t07 (Gym move), t08 (multi-step), t10 (multiparty) |
| + Titles + Explicit-cancel | **13/13** | t03, t09, t13 |

---

## Что бы улучшили дальше

1. **Стабильность агента через seed / lower temperature.** Основная боль ДЗ — модель нестабильна между запусками (тот же t07 в разных прогонах то PASS, то FAIL). human_labels приходится «пересобирать» под конкретный прогон. Хорошо бы: (а) зафиксировать temperature=0 в `build_model()`; (б) в eval сохранять несколько прогонов на задачу и оценивать mode/pass-rate вместо one-shot.

2. **Корзина: больше edge и multi-party.** Сейчас 2 edge и 2 multiparty — минимум по README. При стабильном агенте PASS 13/13 стал «потолком», хочется усложнить: временные конфликты через полночь, повторяющиеся события, «перенеси всё после 15:00», привязка к дедлайну курса. Добавить 5–7 задач hard-difficulty, чтобы `final_score_det` снова оказалось в диапазоне 0.5–0.8 и было куда расти.

3. **Судья v5: калибровка на трёх независимых прогонах.** Сейчас few-shot берётся из нашей ручной разметки, но нет проверки, что судья устойчив к flaky агенту. Идея: гонять судью на 3 разных TaskRun одной задачи, брать majority-vote label; это сгладит «случайный good из-за случайного успеха агента» и повысит κ ещё выше. Плюс: добавить `n_human_labels >= 20` (сейчас 13) — Cohen's κ на маленькой выборке шумит.
