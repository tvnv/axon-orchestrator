# AXON — Référentiel fonctionnel cible V0
31/12/2026 — synthèse non exhaustive, à compléter par arbitrages HITL.
Contexte normatif : [CONTEXT.md](CONTEXT.md). Intentions détaillées et provenance : [registre canonique](.axon/intent/project-intent.md). Architecture historique et AS-IS : [baseline](docs/AXON-ARCHITECTURE-BASELINE.md), à réconcilier avec la cible.

| Périmètre | Comportement cible |
|---|---|
| Gateway | GPT lance et suit des agents CLI, reçoit leurs résultats sans transfert manuel ; usages courts et administration/audit, multi-dépôts selon mandat. |
| CORE | Exécuter les missions et WAVE autorisées, permettre la continuité autonome et la reprise des acquis sans rejeu ni doublon ; GPT/HITL pilote les intentions. |
| Routage | Choisir les modèles disponibles en privilégiant gratuit/low-cost ; poursuivre avec payant si nécessaire. |
| Revue | Optionnelle, ciblée sur les AC et la convergence ; aucune nouvelle exigence inventée. |
| Supervision | Observer les incidents réels, restituer les faits et permettre la récupération autorisée ; détail SYBIL à requalifier. |
| Résultats | Restituer les résultats exploitables, preuves et écarts via Orchestrator #12 ; Git pour les livraisons versionnées. |

Exclusions : budget générique bloquant, revue obligatoire, gouvernance multi-utilisateurs ou production inférée, contrôles sans problème réel. Aucun remplacement obligatoire d'une fonction supprimée.
Les frontières détaillées et les AC non arbitrés restent UNKNOWN ; ce document n'atteste aucune conformité du code. Les décisions historiques compatibles restent applicables ; les décisions récentes explicites prévalent.
