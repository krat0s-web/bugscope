"""Exécution des tests d'un projet et extraction des fichiers suspects."""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# Lignes de traceback pytest en mode --tb=short : "calc/ops.py:12: in average"
_FRAME = re.compile(r"^(?P<path>[\w./\\-]+\.py):(?P<line>\d+):", re.MULTILINE)

_IMPORT = re.compile(r"^\s*(?:from|import)\s+([\w.]+)", re.MULTILINE)


@dataclass
class TestResult:
    passed: bool
    output: str


def run_tests(project: Path, timeout: int = 120) -> TestResult:
    """Lance pytest dans `project` et renvoie le verdict et la sortie complète."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-x", "--tb=short", "-q", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return TestResult(passed=proc.returncode == 0, output=proc.stdout + proc.stderr)


def suspect_files(project: Path, output: str) -> list[Path]:
    """Fichiers cités dans la trace d'erreur, le code source avant les tests.

    C'est l'étape de localisation de faute : on part de la pile d'appels, on garde
    les fichiers du projet, et on place les fichiers hors `tests/` en premier
    (le défaut est plus souvent dans le code que dans le test).
    """
    seen: list[Path] = []
    for m in _FRAME.finditer(output):
        p = (project / m.group("path")).resolve()
        if p.is_file() and project.resolve() in p.parents and p not in seen:
            seen.append(p)

    def is_test(p: Path) -> bool:
        return "tests" in p.relative_to(project.resolve()).parts or p.name.startswith("test_")

    # Un `assert` qui échoue dans le test n'affiche pas le code appelé dans la trace :
    # on ajoute donc les modules du projet importés par les tests suspects.
    for t in [p for p in seen if is_test(p)]:
        for m in _IMPORT.finditer(t.read_text()):
            for cand in (project / (m.group(1).replace(".", "/") + ".py"), project / m.group(1).replace(".", "/") / "__init__.py"):
                cand = cand.resolve()
                if cand.is_file() and cand not in seen:
                    seen.append(cand)

    return sorted(seen, key=is_test)
