from __future__ import annotations

import argparse
import difflib
import shutil
import sys
from pathlib import Path

from .llm import AnthropicLLM
from .repair import repair


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bugscope", description="Répare un bug en validant avec les tests.")
    ap.add_argument("project", type=Path, help="dossier du projet (avec ses tests pytest)")
    ap.add_argument("--attempts", type=int, default=3, help="nombre maximal d'essais (défaut 3)")
    ap.add_argument("--apply", action="store_true", help="écrire le correctif dans le projet")
    args = ap.parse_args(argv)

    out = repair(args.project, AnthropicLLM(), args.attempts)
    for a in out.attempts:
        status = "OK" if a.passed else "échec"
        print(f"[essai {a.number}] {status} {a.file or ''} {a.explanation or a.error}")
    if not out.fixed:
        print("Aucun correctif validé par les tests.")
        return 1
    if not out.attempts:
        print("Les tests passent déjà, rien à corriger.")
        return 0

    src, work = args.project.resolve(), out.workdir
    changed = [p for p in work.rglob("*.py") if p.read_text() != (src / p.relative_to(work)).read_text()]
    for p in changed:
        rel = p.relative_to(work)
        diff = difflib.unified_diff(
            (src / rel).read_text().splitlines(), p.read_text().splitlines(), f"a/{rel}", f"b/{rel}", lineterm=""
        )
        print("\n".join(diff))
        if args.apply:
            shutil.copy(p, src / rel)
    print("Correctif appliqué." if args.apply else "Correctif validé (utilise --apply pour l'écrire).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
