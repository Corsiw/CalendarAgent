"""LLM-as-Judge — СТРОИТЕ ВЫ (ДЗ2).

Дан рабочий каркас: наивный судья v1, разбор ответа, метрики (Cohen's κ, quality score).
Ваша задача — довести судью так, как в лекции (одно изменение за раз) и откалибровать по
своим human labels:

- v2: добавьте конкретные определения уровней (RUBRIC) — обычно самый большой скачок κ;
- v3: отдельный промпт на критерий + Chain-of-Thought;
- v4: few-shot примеры из вашей ручной разметки.

После каждого шага измеряйте κ против human labels (цель overall κ > 0.6) и добавляйте
готовую версию в JUDGES.
"""

from __future__ import annotations

import json
import re

CRITERIA = ["usefulness", "groundedness", "efficiency"]
SCORE_MAP = {"good": 2, "so-so": 1, "bad": 0}

# TODO (v2): конкретные определения good/so-so/bad для каждого критерия.
RUBRIC: dict[str, str] = {
    "usefulness": "TODO: что такое good / so-so / bad для полезности",
    "groundedness": "TODO: ... для обоснованности (факты подтверждены tools)",
    "efficiency": "TODO: ... для эффективности (нет лишних шагов)",
}

# TODO (v4): few-shot примеры из вашей ручной разметки.
FEW_SHOT: dict[str, str] = {}


def trajectory_text(run) -> str:
    lines = [f"Запрос: {run.turns[0]['text']}"]
    for c in run.trajectory:
        lines.append(f"  [tool] {c['name']}({c.get('args', {})})")
    lines.append(f"Финальный ответ: {run.final_text}")
    return "\n".join(lines)


def _parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {}


def _norm(label: str) -> str:
    label = (label or "").strip().lower()
    return label if label in SCORE_MAP else "so-so"


# ── v1: дан как отправная точка (наивный, без определений) ────────────────────────────

def judge_v1(model, task, run) -> dict:
    prompt = (
        "Оцени качество работы агента по критериям usefulness, groundedness, efficiency "
        "(good/so-so/bad).\n\n" + trajectory_text(run) +
        '\n\nОтветь JSON: {"usefulness": "...", "groundedness": "...", "efficiency": "..."}'
    )
    out = _parse(model.invoke(prompt).content)
    return {c: _norm(out.get(c)) for c in CRITERIA}


def judge_v2(model, task, run) -> dict:
    # TODO: тот же промпт, но с конкретными определениями уровней из RUBRIC.
    raise NotImplementedError("Реализуйте judge_v2 (rubric) и добавьте в JUDGES.")


def judge_v3(model, task, run) -> dict:
    # TODO: отдельный промпт на каждый критерий + Chain-of-Thought.
    raise NotImplementedError("Реализуйте judge_v3 (per-criterion + CoT) и добавьте в JUDGES.")


def judge_v4(model, task, run) -> dict:
    # TODO: v3 + few-shot примеры из FEW_SHOT.
    raise NotImplementedError("Реализуйте judge_v4 (few-shot) и добавьте в JUDGES.")


# По мере готовности добавляйте сюда: "v2": judge_v2, "v3": judge_v3, "v4": judge_v4
JUDGES = {"v1": judge_v1}


# ── метрики (даны готовыми) ───────────────────────────────────────────────────────────

def quality_score(labels: dict) -> int:
    return sum(SCORE_MAP[_norm(labels.get(c))] for c in CRITERIA)


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    if n == 0:
        return 0.0
    cats = set(a) | set(b)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def kappa_label(k: float) -> str:
    if k < 0.20:
        return "плохое"
    if k < 0.40:
        return "слабое"
    if k < 0.60:
        return "умеренное"
    if k < 0.80:
        return "существенное"
    return "почти идеальное"
