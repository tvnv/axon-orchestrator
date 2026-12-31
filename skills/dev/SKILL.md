---
name: dev
description: Construire une fonctionnalité minimalement suffisante.
---
# DEV — V0

## Finalité
Construire une fonctionnalité minimalement suffisante.

## Entrées
Entrées : ADD/CHANGE, KEEP, AC et oracle cible.

## Méthode, limites et fin
Construire les scénarios avant modification ; réutiliser uniquement ce qui sert la cible. Éviter anticipation, abstraction et protections non justifiées. ACTOR implémente ; REVIEWER juge les AC et la simplicité. Fin : comportement attendu démontré et KEEP concernés qualifiés.

Appliquer [AGENTS.md](../../AGENTS.md), [CONTEXT.md](../../CONTEXT.md) et [FUNCTIONAL.md](../../FUNCTIONAL.md). Ce skill ne crée aucun nouveau besoin, gate ou rôle logiciel.
