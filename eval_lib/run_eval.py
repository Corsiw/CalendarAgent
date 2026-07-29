"""Run the eval pipeline (eval_lib + agent_lib).

    cd eval_lib
    python run_eval.py --no-judge     # outcome + policy (быстро, без LLM-судьи)
    python run_eval.py                # + LLM-судья + final_score (последняя из JUDGES)
    python run_eval.py --judge v2       # final_score по конкретной версии судьи

По умолчанию **1 прогон на задачу** (экономия токенов). Несколько прогонов — опционально:

    python run_eval.py --k 3          # pass^k для исследования нестабильности

Скoring — см. eval_lib/README.md (``final_score``).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from dotenv import load_dotenv

_EVAL_LIB = Path(__file__).resolve().parent
_REPO = _EVAL_LIB.parent
_AGENT_LIB = _REPO / "agent_lib"
sys.path.insert(0, str(_AGENT_LIB))
sys.path.insert(0, str(_EVAL_LIB / "eval"))

load_dotenv(_AGENT_LIB / ".env")

# Fixed clock for eval: Monday 09:00, first day of fixtures/course_week.json (2026-07-13..17).
# Force-set (not setdefault): must not be overridden by a stray AGENT_NOW in .env.
_EVAL_AGENT_NOW = "2026-07-13T09:00:00"
os.environ["AGENT_NOW"] = _EVAL_AGENT_NOW
os.environ["SCHEDULE_STATE_FILE"] = str(_EVAL_LIB / ".eval_state.json")
os.environ["SCHEDULE_LOG_FILE"] = str(_EVAL_LIB / ".eval_calls.jsonl")

from agent import make_graph  # noqa: E402
from model import build_model  # noqa: E402

from tasks import TASKS  # noqa: E402
from grader import grade_task  # noqa: E402
from checks import POLICIES  # noqa: E402
from runner import run_task  # noqa: E402
from judge import (  # noqa: E402
    JUDGES, CRITERIA, cohen_kappa, kappa_label, normalize_label, parse_judge_result,
)

EXTRA_GRADERS = []
_PROGRESS_FILE = _EVAL_LIB / ".eval_progress.jsonl"


def append_progress(record):
    """Append one durable task, grade, judge or error record."""
    with _PROGRESS_FILE.open("a", encoding="utf-8") as output:
        output.write(json.dumps(record, ensure_ascii=False) + "\n")


def format_rate(value):
    """Format an optional ratio for the CLI report."""
    return f"{value:.0%}" if value is not None else "n/a"


async def stage_run(graph, model, k: int):
    """Run every task and collect deterministic grading signals for each trial."""
    hdr = f"\n=== Прогон: {len(TASKS)} задач"
    if k > 1:
        hdr += f" x {k} trials"
    print(hdr + " ===")
    cols = f"{'id':<5}{'cat':<11}{'dlg':<5}{'state':<7}{'policy':<8}{'verdict'}"
    if k > 1:
        cols = f"{'id':<5}{'cat':<11}{'dlg':<5}{'pass^k':<8}{'state':<7}{'policy':<8}{'verdict'}"
    print(cols)
    print("-" * 60)
    per_task = {}
    for task in TASKS:
        try:
            runs = [await run_task(graph, model, task) for _ in range(k)]
        except Exception as error:
            error_info = {
                "phase": "run",
                "type": type(error).__name__,
                "message": str(error),
            }
            per_task[task.id] = {"error": error_info}
            append_progress({
                "phase": "run",
                "task_id": task.id,
                "status": "error",
                "error": error_info,
            })
            dlg = "yes" if task.dialogue else "-"
            row = f"{task.id:<5}{task.cat:<11}{dlg:<5}"
            if k > 1:
                row += f"{'ERROR':<8}"
            print(row + f"{'ERROR':<7}{'ERROR':<8}ERROR")
            print(f"      runtime: {error_info['type']}: {error_info['message']}")
            continue
        try:
            grades = [
                grade_task(task, run, extra_graders=EXTRA_GRADERS)
                for run in runs
            ]
        except Exception as error:
            error_info = {
                "phase": "grader",
                "type": type(error).__name__,
                "message": str(error),
            }
            per_task[task.id] = {"runs": runs, "error": error_info}
            append_progress({
                "phase": "grader",
                "task_id": task.id,
                "status": "error",
                "error": error_info,
                "runs": [asdict(run) for run in runs],
            })
            print(
                f"{task.id:<5}{task.cat:<11}"
                f"{('yes' if task.dialogue else '-'):<5}"
                f"{'ERROR':<7}{'ERROR':<8}ERROR"
            )
            print(f"      grader: {error_info['type']}: {error_info['message']}")
            continue
        state_errors = [grade.state_error for grade in grades if grade.state_error]
        if state_errors:
            error_info = {
                "phase": "state_check",
                "type": "StateCheckError",
                "message": "; ".join(state_errors),
            }
            per_task[task.id] = {
                "runs": runs,
                "grades": grades,
                "state_flags": [False] * len(grades),
                "error": error_info,
            }
            append_progress({
                "phase": "state_check",
                "task_id": task.id,
                "status": "error",
                "error": error_info,
                "runs": [asdict(run) for run in runs],
                "grades": [asdict(grade) for grade in grades],
            })
            print(
                f"{task.id:<5}{task.cat:<11}"
                f"{('yes' if task.dialogue else '-'):<5}"
                f"{'ERROR':<7}{'ERROR':<8}ERROR"
            )
            print(f"      state check: {error_info['message']}")
            continue
        first_grade = grades[0]
        state_flags = [result.state_ok for result in grades]
        per_task[task.id] = {
            "runs": runs,
            "grades": grades,
            "state_flags": state_flags,
        }
        append_progress({
            "phase": "run",
            "task_id": task.id,
            "status": "complete",
            "runs": [asdict(run) for run in runs],
            "grades": [asdict(grade) for grade in grades],
        })
        dlg = "yes" if task.dialogue else "-"
        row = f"{task.id:<5}{task.cat:<11}{dlg:<5}"
        if k > 1:
            stable = all(state_flags)
            row += f"{('yes' if stable else 'no'):<8}"
        row += (
            f"{('ok' if first_grade.state_ok else 'FAIL'):<7}"
            f"{('ok' if first_grade.policy_ok else 'WARN'):<8}"
            f"{first_grade.verdict}"
        )
        print(row)
        if first_grade.state_error:
            print(f"      state error: {first_grade.state_error}")
        if first_grade.policy_violations:
            print(f"      policy: {', '.join(first_grade.policy_violations)}")
    completed = [data for data in per_task.values() if "error" not in data]
    errors = len(per_task) - len(completed)
    det_pass = sum(data["grades"][0].deterministic_pass for data in completed)
    print("-" * 60)
    print(f"deterministic pass (state+policy): {det_pass}/{len(completed)} evaluated")
    print(f"runtime errors: {errors}/{len(TASKS)} (excluded from score)")
    if k > 1:
        passk = sum(all(data["state_flags"]) for data in completed)
        print(f"pass^{k} (state стабилен на всех trials): {passk}/{len(completed)}")
    return per_task


def stage_judge(model, per_task, judge_version=None):
    """Calibrate all judge versions, then run the selected judge over the full basket."""
    print("\n=== LLM-as-Judge + κ vs human labels ===")
    human = json.loads((_EVAL_LIB / "eval" / "human_labels.json").read_text(encoding="utf-8"))["labels"]
    task_by_id = {t.id: t for t in TASKS}
    ids = [
        tid for tid, data in per_task.items()
        if tid in human and "error" not in data
    ]

    print(f"{'judge':<7}" + "".join(f"{c[:9]:<11}" for c in CRITERIA) + "overall")
    print("-" * 52)
    calibration = {}
    for ver, fn in JUDGES.items():
        preds = {}
        errors = {}
        for tid in ids:
            try:
                raw = fn(model, task_by_id[tid], per_task[tid]["runs"][0])
                labels, reasoning = parse_judge_result(raw)
                preds[tid] = labels
            except Exception as error:
                errors[tid] = {
                    "type": type(error).__name__,
                    "message": str(error),
                }
                append_progress({
                    "phase": "judge_calibration",
                    "judge_version": ver,
                    "task_id": tid,
                    "status": "error",
                    "error": errors[tid],
                })
                continue
            append_progress({
                "phase": "judge_calibration",
                "judge_version": ver,
                "task_id": tid,
                "status": "complete",
                "labels": labels,
                "reasoning": reasoning,
            })
        kappas = []
        row = f"{ver:<7}"
        predicted_ids = list(preds)
        for c in CRITERIA:
            a = [normalize_label(preds[tid][c]) for tid in predicted_ids]
            b = [normalize_label(human[tid][c]) for tid in predicted_ids]
            kc = cohen_kappa(a, b)
            kappas.append(kc)
            row += f"{kc:<11.2f}"
        overall = sum(kappas) / len(kappas) if kappas else 0.0
        calibration[ver] = {
            **dict(zip(CRITERIA, kappas)),
            "overall": overall,
            "n_human_labels": len(predicted_ids),
            "errors": errors,
        }
        row += f"{overall:.2f} ({kappa_label(overall)})"
        print(row)
    print("\nЦель: overall κ > 0.6 на >=15 labels. Главный скачок обычно v1→v2 (RUBRIC).")

    if judge_version is None:
        judge_ver = max(JUDGES.keys(), key=lambda v: int(v[1:]))
    else:
        if judge_version not in JUDGES:
            known = ", ".join(sorted(JUDGES))
            raise SystemExit(
                f"Unknown judge {judge_version!r}. Available in JUDGES: {known}"
            )
        judge_ver = judge_version
    judge_fn = JUDGES[judge_ver]
    final_grades = {}
    final_errors = {}
    for task in TASKS:
        if "error" in per_task[task.id]:
            continue
        try:
            final_grades[task.id] = grade_task(
                task,
                per_task[task.id]["runs"][0],
                model=model,
                judge=judge_fn,
                extra_graders=EXTRA_GRADERS,
            )
        except Exception as error:
            final_errors[task.id] = {
                "phase": "judge_final",
                "type": type(error).__name__,
                "message": str(error),
            }
            append_progress({
                "phase": "judge_final",
                "judge_version": judge_ver,
                "task_id": task.id,
                "status": "error",
                "error": final_errors[task.id],
            })
            continue
        append_progress({
            "phase": "judge_final",
            "judge_version": judge_ver,
            "task_id": task.id,
            "status": "complete",
            "grade": asdict(final_grades[task.id]),
        })
    return judge_ver, final_grades, calibration, final_errors


def build_report(
    per_task,
    judge_version=None,
    final_grades=None,
    calibration=None,
    final_errors=None,
):
    """Build a serializable report with per-layer, per-task and per-category results."""
    final_grades = final_grades or {}
    final_errors = final_errors or {}
    rows = []
    for task in TASKS:
        data = per_task[task.id]
        base = {
            "id": task.id,
            "category": task.cat,
            "difficulty": task.diff,
            "dialogue": task.dialogue,
            "query": task.query,
            "expected": task.expected,
            "must_not": task.must_not,
        }
        runtime_error = data.get("error") or final_errors.get(task.id)
        if "error" in data:
            run = data.get("runs", [None])[0]
            result = data.get("grades", [None])[0]
            rows.append({
                **base,
                "status": "error",
                "runtime_error": runtime_error,
                "state": result.state_ok if result else None,
                "state_error": result.state_error if result else None,
                "policy": result.policy_ok if result else None,
                "policy_violations": result.policy_violations if result else [],
                "judge": None,
                "judge_reasoning": None,
                "judge_all_good": None,
                "custom_graders": result.extra_grades if result else {},
                "deterministic_pass": None,
                "final_pass": None,
                "verdict": "ERROR",
                "strict_checks": {
                    "state": {
                        "type": "task.check",
                        "ok": result.state_ok,
                        "error": result.state_error,
                    },
                    "policies": {
                        "type": "policy",
                        "ok": result.policy_ok,
                        "enabled": [
                            {"id": policy, "description": POLICIES[policy]}
                            for policy in task.policies
                        ],
                        "violations": result.policy_violations,
                    },
                    "extra_graders": {
                        "type": "extra_grader",
                        "results": result.extra_grades,
                    },
                } if result else None,
                "latency_s": round(run.latency_seconds, 3) if run else None,
                "tool_calls": run.tool_calls if run else [],
                "trajectory": run.trajectory if run else [],
                "initial_events": run.initial_events if run else [],
                "final_events": run.final_events if run else [],
                "final_answer": run.final_answer if run else "",
            })
            continue
        run = data["runs"][0]
        result = final_grades.get(task.id, data["grades"][0])
        rows.append({
            **base,
            "status": "error" if runtime_error else "complete",
            "runtime_error": runtime_error,
            "state": result.state_ok,
            "state_error": result.state_error,
            "policy": result.policy_ok,
            "policy_violations": result.policy_violations,
            "judge": None if runtime_error else result.judge_labels,
            "judge_reasoning": None if runtime_error else result.judge_reasoning,
            "judge_all_good": None if runtime_error else result.judge_pass,
            "custom_graders": result.extra_grades,
            "deterministic_pass": result.deterministic_pass,
            "final_pass": None if runtime_error else result.final_pass,
            "verdict": "ERROR" if runtime_error else result.verdict,
            "strict_checks": {
                "state": {
                    "type": "task.check",
                    "ok": result.state_ok,
                    "error": result.state_error,
                },
                "policies": {
                    "type": "policy",
                    "ok": result.policy_ok,
                    "enabled": [
                        {"id": policy, "description": POLICIES[policy]}
                        for policy in task.policies
                    ],
                    "violations": result.policy_violations,
                },
                "extra_graders": {
                    "type": "extra_grader",
                    "results": result.extra_grades,
                },
            },
            "latency_s": round(run.latency_seconds, 3),
            "tool_calls": run.tool_calls,
            "trajectory": run.trajectory,
            "initial_events": run.initial_events,
            "final_events": run.final_events,
            "final_answer": run.final_answer,
        })

    by_category = {}
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["category"]].append(row)
    for category, items in sorted(grouped.items()):
        evaluated = [item for item in items if item["status"] == "complete"]
        n_evaluated = len(evaluated)
        by_category[category] = {
            "tasks": len(items),
            "evaluated": n_evaluated,
            "errors": len(items) - n_evaluated,
            "state_rate": (
                sum(item["state"] for item in evaluated) / n_evaluated
                if n_evaluated else None
            ),
            "policy_rate": (
                sum(item["policy"] for item in evaluated) / n_evaluated
                if n_evaluated else None
            ),
            "final_rate": (
                sum(item["final_pass"] for item in evaluated) / n_evaluated
                if n_evaluated else None
            ),
        }
        if judge_version:
            by_category[category]["criteria"] = {
                criterion: (
                    sum(
                        item["judge"][criterion] == "good"
                        for item in evaluated
                    ) / n_evaluated
                    if n_evaluated else None
                )
                for criterion in CRITERIA
            }

    evaluated_rows = [row for row in rows if row["status"] == "complete"]
    aggregate = {
        "tasks": len(rows),
        "evaluated": len(evaluated_rows),
        "errors": len(rows) - len(evaluated_rows),
        "state_pass": sum(row["state"] for row in evaluated_rows),
        "policy_pass": sum(row["policy"] for row in evaluated_rows),
        "deterministic_pass": sum(
            row["deterministic_pass"] for row in evaluated_rows
        ),
        "final_pass": sum(row["final_pass"] for row in evaluated_rows),
    }
    if judge_version:
        aggregate["criteria_good"] = {
            criterion: sum(
                row["judge"][criterion] == "good" for row in evaluated_rows
            )
            for criterion in CRITERIA
        }
        aggregate["judge_all_good"] = sum(
            row["judge_all_good"] for row in evaluated_rows
        )

    return {
        "agent_now": _EVAL_AGENT_NOW,
        "judge_version": judge_version,
        "criteria": CRITERIA,
        "aggregate": aggregate,
        "by_category": by_category,
        "calibration": calibration or {},
        "tasks": rows,
    }


def print_report(report):
    """Print the report as per-task, aggregate and per-category tables."""
    rows = report["tasks"]
    if report["judge_version"]:
        print(f"\n=== По задачам: state + policy + judge «{report['judge_version']}» ===")
        print(
            f"{'id':<5}{'cat':<11}{'state':<7}{'policy':<8}"
            + "".join(f"{criterion[:9]:<11}" for criterion in CRITERIA)
            + "final"
        )
        print("-" * 82)
        for row in rows:
            if row["status"] == "error":
                print(
                    f"{row['id']:<5}{row['category']:<11}"
                    f"{'ERROR':<7}{'ERROR':<8}"
                    + "".join(f"{'ERROR':<11}" for _ in CRITERIA)
                    + "ERROR"
                )
                error = row["runtime_error"]
                print(f"      runtime: {error['type']}: {error['message']}")
                continue
            print(
                f"{row['id']:<5}{row['category']:<11}"
                f"{('ok' if row['state'] else 'FAIL'):<7}"
                f"{('ok' if row['policy'] else 'FAIL'):<8}"
                + "".join(f"{row['judge'][criterion]:<11}" for criterion in CRITERIA)
                + ("PASS" if row["final_pass"] else "FAIL")
            )
            if row["state_error"]:
                print(f"      state error: {row['state_error']}")
            if row["policy_violations"]:
                print(f"      policy: {', '.join(row['policy_violations'])}")
            if row.get("judge_reasoning") and row.get("judge"):
                for criterion in CRITERIA:
                    if row["judge"].get(criterion) == "bad":
                        why = row["judge_reasoning"].get(criterion)
                        if why:
                            print(f"      judge {criterion}: {why}")

    aggregate = report["aggregate"]
    total = aggregate["evaluated"]
    print("\n=== Сводка ===")
    print(f"evaluated:         {total}/{aggregate['tasks']}")
    print(f"runtime errors:    {aggregate['errors']}/{aggregate['tasks']} (excluded from score)")
    print(f"state:             {aggregate['state_pass']}/{total}")
    print(f"policy:            {aggregate['policy_pass']}/{total}")
    print(f"state AND policy:  {aggregate['deterministic_pass']}/{total}")
    if "criteria_good" in aggregate:
        for criterion in CRITERIA:
            print(f"{criterion + ':':<19}{aggregate['criteria_good'][criterion]}/{total} good")
        print(f"judge all good:    {aggregate['judge_all_good']}/{total}")
    score_name = "final_score" if report["judge_version"] else "final_score_det"
    if total:
        print(f"{score_name + ':':<19}{aggregate['final_pass']}/{total} "
              f"({100 * aggregate['final_pass'] / total:.0f}%)")
    else:
        print(f"{score_name + ':':<19}n/a (no successfully evaluated tasks)")

    print("\n=== По категориям ===")
    header = f"{'category':<13}{'n':<5}{'eval':<6}{'err':<5}{'state':<9}{'policy':<9}"
    if report["judge_version"]:
        header += "".join(f"{criterion[:5]:<8}" for criterion in CRITERIA)
    print(header + "final")
    for category, data in report["by_category"].items():
        row = (
            f"{category:<13}{data['tasks']:<5}"
            f"{data['evaluated']:<6}{data['errors']:<5}"
            f"{format_rate(data['state_rate']):<9}{format_rate(data['policy_rate']):<9}"
        )
        if report["judge_version"]:
            row += "".join(
                f"{format_rate(data['criteria'][criterion]):<8}"
                for criterion in CRITERIA
            )
        print(row + format_rate(data["final_rate"]))


def save_report(report, path):
    """Persist the complete report as UTF-8 JSON."""
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nJSON report: {path}")


async def main():
    """Parse CLI options, run the pipeline and save its report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=1, help="прогонов на задачу (по умолчанию 1)")
    ap.add_argument("--no-judge", action="store_true", help="без LLM-судьи")
    ap.add_argument(
        "--judge",
        default=None,
        metavar="vN",
        help="версия судьи для final_score (напр. v2); по умолчанию — последняя из JUDGES",
    )
    ap.add_argument("--flaky", type=float, default=0.0)
    ap.add_argument(
        "--report",
        type=Path,
        default=_EVAL_LIB / ".eval_report.json",
        help="куда записать подробный JSON-отчёт",
    )
    ap.add_argument(
        "--progress",
        type=Path,
        default=_EVAL_LIB / ".eval_progress.jsonl",
        help="куда инкрементально записывать задачи, оценки и ошибки",
    )
    args = ap.parse_args()
    global _PROGRESS_FILE
    _PROGRESS_FILE = args.progress
    _PROGRESS_FILE.unlink(missing_ok=True)

    if args.flaky > 0:
        os.environ["SCHEDULE_FLAKY_RATE"] = str(args.flaky)
        os.environ.setdefault("SCHEDULE_FLAKY_SEED", "eval")

    graph = await make_graph()
    model = build_model()

    per_task = await stage_run(graph, model, args.k)

    if args.no_judge:
        report = build_report(per_task)
        print_report(report)
        save_report(report, args.report)
        print("Для полного final_score прогоните без --no-judge после калибровки судьи.")
    else:
        judge_version, final_grades, calibration, final_errors = stage_judge(
            model, per_task, args.judge
        )
        report = build_report(
            per_task,
            judge_version,
            final_grades,
            calibration,
            final_errors,
        )
        print_report(report)
        save_report(report, args.report)


if __name__ == "__main__":
    asyncio.run(main())
