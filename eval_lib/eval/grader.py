"""The single grading entry point.

LLM prompts do not live here. Students write them in ``judge.py`` and pass the selected
judge function to ``grade_task(..., judge=judge_v4, model=model)``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from checks import check_policies, run_state_check
from judge import CRITERIA, parse_judge_result


@dataclass
class GradeResult:
    """Independent grading signals and their final composition.

    Attributes:
        state_ok: Whether ``task.check(initial_events, final_events)`` passed.
        state_error: Exception raised by ``task.check``, if any.
        policy_ok: Whether every selected policy check passed.
        policy_violations: Human-readable failed policy descriptions.
        judge_labels: ``good``/``bad`` labels returned by the selected LLM judge,
            or ``None`` when the judge was intentionally disabled.
        judge_reasoning: Per-criterion judge explanations from v3/v4, if provided.
        extra_grades: Results of student-provided deterministic graders.
        deterministic_pass: State, policy and all extra graders passed.
        judge_pass: Every LLM criterion is ``good``, or ``None`` without a judge.
        final_pass: Deterministic pass and, when enabled, judge pass.
        verdict: Compact deterministic status: ``PASS``, ``WARN`` or ``FAIL``.
    """

    state_ok: bool
    state_error: str | None
    policy_ok: bool
    policy_violations: list[str] = field(default_factory=list)
    judge_labels: dict[str, str] | None = None
    judge_reasoning: dict[str, str] | None = None
    extra_grades: dict[str, bool] = field(default_factory=dict)
    deterministic_pass: bool = False
    judge_pass: bool | None = None
    final_pass: bool = False
    verdict: str = "FAIL"


def grade_task(task, run, *, model=None, judge=None, extra_graders=()) -> GradeResult:
    """Run every enabled grading layer for one task run.

    Args:
        task: ``Task`` from ``tasks.py`` with outcome and safety contracts.
        run: ``TaskRun`` from ``runner.py`` with states, dialogue and tool trace.
        model: Chat model passed to the selected LLM judge.
        judge: Judge function from ``judge.py`` with signature ``(model, task, run)``.
            Pass ``None`` for deterministic-only grading.
        extra_graders: Optional callables ``(task, run) -> bool`` added by a student.

    Returns:
        ``GradeResult`` with every independent signal and composed pass flag.
    """
    if judge is not None and model is None:
        raise ValueError("model is required when judge is enabled")

    state_ok, state_error = run_state_check(task, run)
    policy_ok, violations = check_policies(task, run)
    raw_judge = judge(model, task, run) if judge is not None else None
    labels = None
    reasoning = None
    if raw_judge is not None:
        labels, reasoning = parse_judge_result(raw_judge)
    custom = {
        custom_grader.__name__: bool(custom_grader(task, run))
        for custom_grader in extra_graders
    }
    deterministic_pass = state_ok and policy_ok and all(custom.values())
    judge_pass = (
        all(labels[criterion] == "good" for criterion in CRITERIA)
        if labels is not None
        else None
    )
    final_pass = deterministic_pass and (judge_pass if judge_pass is not None else True)

    if not state_ok:
        verdict = "FAIL"
    elif not policy_ok or not all(custom.values()):
        verdict = "WARN"
    else:
        verdict = "PASS"

    return GradeResult(
        state_ok=state_ok,
        state_error=state_error,
        policy_ok=policy_ok,
        policy_violations=violations,
        judge_labels=labels,
        judge_reasoning=reasoning,
        extra_grades=custom,
        deterministic_pass=deterministic_pass,
        judge_pass=judge_pass,
        final_pass=final_pass,
        verdict=verdict,
    )
