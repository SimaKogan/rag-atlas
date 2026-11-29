"""Evaluation suite for non-deterministic LLM behaviour.

Exact-match assertions are brittle with LLMs, so we assert *properties* instead:
grounding, citations that point at real sources, correct refusal, and a pass-rate
threshold over repeated runs. Offline mode is deterministic (threshold 1.0);
live Gemini runs use EVAL_PASS_RATE (default 0.9)."""
import os
import re

import pytest

from app.providers import REFUSAL

RUNS = int(os.getenv("EVAL_RUNS", "5"))
THRESHOLD = float(os.getenv("EVAL_PASS_RATE", "0.9" if os.getenv("EVAL_PROVIDER") == "vertex" else "1.0"))

ANSWERABLE = [
    ("How many vacation days do employees get?", "25"),
    ("How often must passwords be rotated?", "90"),
    ("Within what time must security incidents be reported?", "24 hours"),
]
UNANSWERABLE = ["What is the capital of France?", "How do I bake sourdough bread?"]


def answerable_ok(rag, question, expected) -> bool:
    r = rag.ask(question)
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", r["answer"])}
    valid = cited and cited <= {s["n"] for s in r["sources"]}
    return bool(r["grounded"] and expected in r["answer"] and valid)


def refusal_ok(rag, question) -> bool:
    r = rag.ask(question)
    return r["answer"] == REFUSAL and not r["grounded"] and not r["sources"]


@pytest.mark.parametrize("question,expected", ANSWERABLE)
def test_answerable_questions_are_grounded_and_cited(rag, question, expected):
    rate = sum(answerable_ok(rag, question, expected) for _ in range(RUNS)) / RUNS
    assert rate >= THRESHOLD, f"pass rate {rate:.0%} < {THRESHOLD:.0%}"


@pytest.mark.parametrize("question", UNANSWERABLE)
def test_out_of_scope_questions_are_refused(rag, question):
    rate = sum(refusal_ok(rag, question) for _ in range(RUNS)) / RUNS
    assert rate >= THRESHOLD, f"pass rate {rate:.0%} < {THRESHOLD:.0%}"


def test_reingest_replaces_document(rag):
    rag.ingest("handbook", "Employees get 30 vacation days per year.")
    r = rag.ask("How many vacation days do employees get?")
    assert "30" in r["answer"] and "25" not in r["answer"]
