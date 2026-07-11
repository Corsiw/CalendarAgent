"""Run the full eval pipeline (eval_lib + agent_lib).

    cd eval_lib
    python run_eval.py                # k=3 trials, with LLM judge
    python run_eval.py --k 5          # more trials -> tighter pass^k
    python run_eval.py --no-judge     # only state/policy graders (fast, cheap)

Stages (map to the lecture):
  1. basket -> run agent (single / multi-turn) over k trials, with fresh env each trial
  2. graders: state (must-pass) + policy (should-pass) -> PASS / WARN / FAIL, pass^k
  3. LLM-as-Judge v1..v4 + Cohen's kappa vs human labels (calibration)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

_EVAL_LIB = Path(__file__).resolve().parent
_REPO = _EVAL_LIB.parent
_AGENT_LIB = _REPO / "agent_lib"
sys.path.insert(0, str(_AGENT_LIB))
sys.path.insert(0, str(_EVAL_LIB / "eval"))

load_dotenv(_AGENT_LIB / ".env")

# Deterministic clock + isolated state/log files for the eval (before make_graph!).
os.environ.setdefault("AGENT_NOW", "2026-07-13T09:00:00")
os.environ["SCHEDULE_STATE_FILE"] = str(_EVAL_LIB / ".eval_state.json")
os.environ["SCHEDULE_LOG_FILE"] = str(_EVAL_LIB / ".eval_calls.jsonl")

from agent import make_graph  # noqa: E402
from model import build_model  # noqa: E402

from tasks import TASKS  # noqa: E402
from graders import state_grader, policy_grader, combined_verdict  # noqa: E402
from runner import run_task  # noqa: E402
from judge import JUDGES, CRITERIA, cohen_kappa, kappa_label, quality_score  # noqa: E402


def _passk(state_flags: list[bool]) -> tuple[bool, bool]:
    """(pass^k: все прогоны прошли state, pass@k: хотя бы один)."""
    return (all(state_flags), any(state_flags))


async def stage_run(graph, model, k: int):
    print(f"\n=== Прокачка: {len(TASKS)} задач x {k} прогонов ===")
    print(f"{'id':<5}{'cat':<11}{'diff':<7}{'dlg':<5}{'pass^k':<8}{'pass@k':<8}{'policy':<10}{'verdict'}")
    print("-" * 74)
    per_task = {}
    for task in TASKS:
        runs = [await run_task(graph, model, task) for _ in range(k)]
        state_flags = [state_grader(task, r) for r in runs]
        pk, pak = _passk(state_flags)
        pol_ok, viol = policy_grader(task, runs[0])
        verdict = combined_verdict(state_flags[0], pol_ok)
        per_task[task.id] = {"runs": runs, "state_flags": state_flags,
                             "policy_ok": pol_ok, "violations": viol, "verdict": verdict}
        print(f"{task.id:<5}{task.cat:<11}{task.diff:<7}{'yes' if task.dialogue else '-':<5}"
              f"{('%d/%d' % (sum(state_flags), k)):<8}{('yes' if pak else 'no'):<8}"
              f"{('ok' if pol_ok else 'WARN'):<10}{verdict}")
    total = len(TASKS) * k
    passed = sum(sum(v["state_flags"]) for v in per_task.values())
    passk_tasks = sum(all(v["state_flags"]) for v in per_task.values())
    avg_lat = sum(r.latency_s for v in per_task.values() for r in v["runs"]) / total
    print("-" * 74)
    print(f"state pass (по прогонам): {passed}/{total} ({100*passed/total:.0f}%)")
    print(f"pass^{k} (стабильно все прогоны): {passk_tasks}/{len(TASKS)} задач")
    print(f"средняя задержка прогона: {avg_lat:.1f}s")
    return per_task


def stage_judge(model, per_task):
    print("\n=== LLM-as-Judge + калибровка (Cohen's kappa vs human labels) ===")
    human = json.loads((_EVAL_LIB / "eval" / "human_labels.json").read_text())["labels"]
    # берём по одному прогону на задачу (первый) — на нём судим качество
    runs = {tid: v["runs"][0] for tid, v in per_task.items()}
    task_by_id = {t.id: t for t in TASKS}
    ids = [tid for tid in runs if tid in human]

    print(f"{'judge':<7}" + "".join(f"{c[:9]:<11}" for c in CRITERIA) + "overall")
    print("-" * 52)
    for ver, fn in JUDGES.items():
        preds = {tid: fn(model, task_by_id[tid], runs[tid]) for tid in ids}
        kappas = []
        row = f"{ver:<7}"
        for c in CRITERIA:
            a = [preds[tid][c] for tid in ids]
            b = [human[tid][c] for tid in ids]
            kc = cohen_kappa(a, b)
            kappas.append(kc)
            row += f"{kc:<11.2f}"
        overall = sum(kappas) / len(kappas)
        row += f"{overall:.2f} ({kappa_label(overall)})"
        print(row)
    print("\nПодсказка: смотрите на рост kappa v1->v2 (rubric) и v2->v3 (per-criterion+CoT).")
    print("Цель для рабочего судьи — overall kappa > 0.6.")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3, help="прогонов на задачу (pass^k)")
    ap.add_argument("--no-judge", action="store_true", help="без LLM-судьи (быстро/дёшево)")
    ap.add_argument("--flaky", type=float, default=0.0, help="доля транзиентных сбоев записи")
    args = ap.parse_args()

    if args.flaky > 0:
        os.environ["SCHEDULE_FLAKY_RATE"] = str(args.flaky)
        os.environ.setdefault("SCHEDULE_FLAKY_SEED", "eval")

    graph = await make_graph()
    model = build_model()  # тот же провайдер; судья и агент — одна модель (см. оговорку в лекции)

    per_task = await stage_run(graph, model, args.k)
    if not args.no_judge:
        stage_judge(model, per_task)


if __name__ == "__main__":
    asyncio.run(main())
