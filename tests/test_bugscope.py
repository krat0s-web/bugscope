import json
import shutil
from pathlib import Path

from bugscope.repair import parse_reply, repair
from bugscope.runner import run_tests, suspect_files

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "buggy_project"


class FakeLLM:
    """Renvoie une suite de réponses prédéfinies."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, system, user):
        self.prompts.append(user)
        return self.replies.pop(0)


def fix_reply(denominator):
    src = (EXAMPLE / "stats.py").read_text().replace("(len(values) - 1)", denominator)
    return json.dumps({"file": "stats.py", "explanation": "mauvais diviseur", "content": src})


def test_example_really_fails():
    assert not run_tests(EXAMPLE).passed


def test_suspects_put_source_before_tests():
    files = suspect_files(EXAMPLE, run_tests(EXAMPLE).output)
    assert [f.name for f in files] == ["stats.py", "test_stats.py"]


def test_parse_reply_accepts_code_fence():
    raw = '```json\n{"file": "a.py", "explanation": "x", "content": "y"}\n```'
    assert parse_reply(raw)["file"] == "a.py"


def test_repair_succeeds_and_leaves_original_untouched():
    before = (EXAMPLE / "stats.py").read_text()
    out = repair(EXAMPLE, FakeLLM(fix_reply("len(values)")))
    assert out.fixed and out.attempts[0].passed
    assert (EXAMPLE / "stats.py").read_text() == before
    shutil.rmtree(out.workdir.parent)


def test_failed_fix_is_rolled_back_then_second_attempt_works():
    llm = FakeLLM(fix_reply("(len(values) + 1)"), fix_reply("len(values)"))
    out = repair(EXAMPLE, llm)
    assert out.fixed and len(out.attempts) == 2
    assert "déjà rejetées" in llm.prompts[1]
    shutil.rmtree(out.workdir.parent)


def test_model_cannot_edit_tests():
    bad = json.dumps({"file": "tests/test_stats.py", "explanation": "x", "content": "pass"})
    out = repair(EXAMPLE, FakeLLM(bad), max_attempts=1)
    assert not out.fixed and "test" in out.attempts[0].error
    shutil.rmtree(out.workdir.parent)
