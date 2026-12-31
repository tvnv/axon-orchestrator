---
name: delete
description: Supprimer réellement un comportement exclu et son implémentation devenue inutile.
---
# DELETE — V0

## Finalité
Supprimer réellement un comportement exclu et son implémentation devenue inutile.

## Entrées
Entrées : DELETE explicites, KEEP, baseline, AC mesurables.

## Méthode, limites et fin
Avant modification, construire un oracle négatif discriminant : reproduire le comportement DELETE sur baseline (oracle échoue), puis démontrer son absence sur cible (oracle réussit). Écarter faux succès par panne, masquage ou indisponibilité ; qualifier tous les scénarios DELETE et KEEP concernés. Supprimer les traitements et tests obsolètes, ne pas remplacer systématiquement. ACTOR exécute ; REVIEWER juge la disparition, sans requalifier le legacy exclu. Fin : 100 % des scénarios DELETE validés, aucune implémentation résiduelle injustifiée, KEEP qualifiés ; mesurer réduction nette et expliquer tout résidu.

Appliquer [AGENTS.md](../../AGENTS.md), [CONTEXT.md](../../CONTEXT.md) et [FUNCTIONAL.md](../../FUNCTIONAL.md). Ce skill ne crée aucun nouveau besoin, gate ou rôle logiciel.
