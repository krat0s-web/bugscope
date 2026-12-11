# bugscope

Outil en ligne de commande qui **localise** un bug à partir d'un test qui échoue, demande un correctif à un LLM (API Claude) et **ne le garde que si les tests repassent**.

Prolongement pratique de mon rapport de recherche sur l'usage des LLM pour le débogage automatisé (Master 1 MIAGE, Université Paris Nanterre).

## Principe

1. **Exécuter** les tests du projet (`pytest`) et capturer la sortie.
2. **Localiser** : extraire de la trace les fichiers suspects. Le code source passe avant les tests, et les modules importés par un test en échec sont ajoutés (un `assert` qui échoue n'affiche pas le code appelé dans la trace).
3. **Proposer** : envoyer au modèle la sortie des tests et le code des fichiers suspects. Il répond en JSON (fichier, explication, contenu corrigé).
4. **Valider** : appliquer le correctif sur une **copie** du projet et relancer les tests. S'ils échouent, le correctif est annulé et le modèle reçoit la liste des tentatives rejetées pour l'essai suivant.

Garde-fous : le projet d'origine n'est jamais modifié sans `--apply`, et le modèle n'a pas le droit de modifier un fichier de test (il pourrait sinon « réparer » en affaiblissant le test).

## Utilisation

```bash
pip install -e .
export ANTHROPIC_API_KEY=...        # clé API Anthropic
bugscope examples/buggy_project             # montre le correctif validé
bugscope examples/buggy_project --apply     # l'écrit dans le projet
```

Le modèle se règle avec `BUGSCOPE_MODEL` (défaut : `claude-sonnet-5-5`).

L'exemple `examples/buggy_project` contient une moyenne qui divise par `n - 1` au lieu de `n`.

## Tests

```bash
pytest
```

Les tests utilisent un faux modèle : ils vérifient la localisation, l'annulation d'un correctif raté, la deuxième tentative et le refus de modifier un test, sans appeler l'API ni coûter quoi que ce soit.

## Limites

- Un seul fichier corrigé par tentative.
- Python et pytest uniquement.
- Un correctif qui fait passer les tests n'est pas forcément correct : il reste à relire le diff. C'est le même constat que dans la littérature (sur-ajustement aux tests).
