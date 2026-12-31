# AGENTS.md — Axon Orchestrator

## Contrat de développement DEV — 31/12/2026
Lire [CONTEXT.md](CONTEXT.md), [FUNCTIONAL.md](FUNCTIONAL.md) et les intentions applicables du [registre canonique](.axon/intent/project-intent.md) sur le ref d'intégration autorisé, indépendamment du candidat examiné. Les arbitrages récents prévalent sur les prescriptions historiques incompatibles.

- Implémenter uniquement les comportements demandés ; aucune contrainte structurante inférée, aucun contrôle pour un problème inexistant, aucune anticipation de besoins futurs.
- Choisir la solution minimalement suffisante ; préférer adaptation du processus ou des instructions à une automatisation inutile.
- Mandat léger : intention, périmètre, KEEP, ADD/CHANGE, DELETE, AC, oracle, DONE ; omettre les champs sans objet. Aucun nouveau gate d'admission.
- Construire les oracles fonctionnels avant modification. Les tests historiques ne font pas autorité ; reconstruire les tests obsolètes depuis la cible.
- DELETE : démontrer le comportement sur baseline puis son absence sur cible (oracle négatif échoue puis réussit), sans faux succès par panne/masquage ; valider tous les scénarios DELETE et les KEEP concernés. Ne pas remplacer systématiquement.
- ACTOR : autonomie technique, correction proportionnée, arrêt lorsque les AC sont atteints. Soumettre à GPT les ambiguïtés structurantes sans inventer de besoin.
- REVIEWER : optionnel, read-only, ciblé sur la convergence ; distinguer preuves, défauts et inconnues ; ne pas préserver un comportement exclu ni introduire de nouvelles exigences. Son absence ne constitue pas un défaut.
- FREE FIRST, low-cost privilégié, fallback payant autorisé ; pas de contrôle budgétaire générique bloquant. Ne pas renouveler implicitement un mandat historique.
- Git : préserver les acquis, éviter doublons/rejeu, ZERO ORPHAN PR/BRANCH. RESULT Orchestrator #12 avec SHA, AC, preuves et résidus réels ; ne pas déclarer GREEN sans preuve pertinente.
- DEV uniquement ; aucune autorisation implicite PROD ni exposition de secrets/données client. La perfection n'est pas recherchée.

## Skills composables — V0
GPT sélectionne les instructions utiles au mandat : posture [ACTOR](skills/actor/SKILL.md) ou [REVIEWER](skills/reviewer/SKILL.md), granularité [TASK](skills/task/SKILL.md) ou [WAVE](skills/wave/SKILL.md), nature [DEV](skills/dev/SKILL.md), [DELETE](skills/delete/SKILL.md) ou [CONVERGENCE](skills/convergence/SKILL.md). Ne charger que les skills pertinents ; aucune combinaison obligatoire ni moteur de sélection. Exemple : REVIEWER + WAVE + CONVERGENCE ; ACTOR + TASK + DELETE. DELETE prévaut sur les réflexes de préservation du legacy exclu. Les AC du mandat et la cible fonctionnelle gouvernent le verdict ; les skills ne les étendent pas. REVIEWER optionnel. Aucun nouveau gate.

## Provenance des instructions précédentes
Les instructions antérieures restent consultables dans Git au blob 4977f8862b79a13683c160898ddb4ad61aba4a2c. Le présent contrat remplace leurs prescriptions DEV incompatibles ; les obligations compatibles de provenance, revue indépendante et autorisation restent applicables.
