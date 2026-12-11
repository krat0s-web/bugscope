"""Boucle localiser -> proposer -> valider."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .llm import LLM
from .runner import run_tests, suspect_files

SYSTEM = (
    "Tu es un assistant de débogage. On te donne la sortie d'un test qui échoue et le code "
    "des fichiers suspects. Corrige le BUG dans le code source, sans modifier les tests ni "
    "changer le comportement attendu par les tests. Réponds UNIQUEMENT par un objet JSON : "
    '{"file": "chemin relatif du fichier à corriger", '
    '"explanation": "cause du bug en 1 à 2 phrases", '
    '"content": "contenu COMPLET du fichier corrigé"}'
)


@dataclass
class Attempt:
    number: int
    file: str | None = None
    explanation: str = ""
    passed: bool = False
    error: str = ""


@dataclass
class Outcome:
    fixed: bool
    attempts: list[Attempt] = field(default_factory=list)
    workdir: Path | None = None


def build_prompt(project: Path, output: str, files: list[Path], previous: list[Attempt]) -> str:
    parts = ["## Sortie des tests\n```\n" + output[-4000:] + "\n```"]
    for f in files:
        rel = f.relative_to(project.resolve())
        parts.append(f"## Fichier {rel}\n```python\n{f.read_text()}\n```")
    failed = [a for a in previous if not a.passed and a.explanation]
    if failed:
        parts.append(
            "## Tentatives déjà rejetées (les tests échouent encore)\n"
            + "\n".join(f"- {a.file}: {a.explanation}" for a in failed)
        )
    return "\n\n".join(parts)


def parse_reply(reply: str) -> dict:
    """Extrait l'objet JSON, même si le modèle l'entoure de ```json."""
    m = re.search(r"\{.*\}", reply, re.DOTALL)
    if not m:
        raise ValueError("aucun objet JSON dans la réponse")
    data = json.loads(m.group(0))
    for key in ("file", "explanation", "content"):
        if not isinstance(data.get(key), str):
            raise ValueError(f"champ manquant : {key}")
    return data


def repair(project: Path, llm: LLM, max_attempts: int = 3) -> Outcome:
    """Travaille sur une COPIE du projet ; l'original n'est jamais modifié ici."""
    project = project.resolve()
    work = Path(tempfile.mkdtemp(prefix="bugscope-")).resolve() / project.name
    shutil.copytree(project, work, ignore=shutil.ignore_patterns("__pycache__", ".git", ".venv"))

    baseline = run_tests(work)
    if baseline.passed:
        return Outcome(fixed=True, workdir=work)

    out = Outcome(fixed=False, workdir=work)
    current = baseline
    for n in range(1, max_attempts + 1):
        attempt = Attempt(number=n)
        out.attempts.append(attempt)
        files = suspect_files(work, current.output)
        if not files:
            attempt.error = "aucun fichier suspect trouvé dans la trace"
            break
        try:
            data = parse_reply(llm.complete(SYSTEM, build_prompt(work, current.output, files, out.attempts[:-1])))
            target = (work / data["file"]).resolve()
            if work not in target.parents or not target.is_file():
                raise ValueError(f"fichier invalide : {data['file']}")
            if "tests" in target.relative_to(work).parts or target.name.startswith("test_"):
                raise ValueError("le modèle a voulu modifier un test, refusé")
        except (ValueError, json.JSONDecodeError) as e:
            attempt.error = str(e)
            continue

        original = target.read_text()
        target.write_text(data["content"])
        attempt.file, attempt.explanation = data["file"], data["explanation"]
        result = run_tests(work)
        attempt.passed = result.passed
        if result.passed:
            out.fixed = True
            return out
        target.write_text(original)  # on annule le correctif raté
        current = run_tests(work)
    return out
