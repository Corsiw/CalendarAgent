"""Eval harness for the scheduling agent (praktika_1).

Modules map 1:1 to the lecture pipeline:

- ``tasks``      — the basket (задача = запрос + начальное состояние среды + goal state)
- ``graders``    — state (outcome, must-pass) + policy (trajectory) graders
- ``iron_user``  — LLM user simulator for dialogue tasks
- ``judge``      — LLM-as-Judge (v1..v4) + Cohen's kappa calibration
- ``runner``     — runs the agent over tasks (single/multi-turn, k trials)

Entry point: ``python run_eval.py``.
"""
