# Axon — Registre historique des intentions projet

> Export de contexte compressé — 2026-10-09. **Document de travail**, non preuve d'implémentation. À versionner dans `.axon/intent/project-intent.md`.
>
> Sources : synthèses de mémoire conversationnelle accessibles et rappels historiques retrouvés. Les références aux dates, dépôts et issues servent de pistes de vérification, pas de liens probants vérifiés dans Git au moment de cet export.

## 1. Intention directrice

**Assurer la continuité autonome des WAVE Axon, avec un minimum d'interventions humaines.** La vitesse de développement et le benchmark des modèles sont désormais secondaires : le goulot se situe dans la continuité d'exécution, la validation fonctionnelle et la convergence après livraison.

- Axon C est l'exécuteur unique des WAVE (décision du 07/10/2026).
- Axon-stabilizer observe, détecte, diagnostique et orchestre les corrections/reprises ; Axon S peut intervenir pour corriger Axon C, mais ne doit pas devenir un second exécuteur des WAVE.
- GPT réalise la revue indépendante au niveau WAVE, compare le code livré aux intentions, produit des écarts et prépare des issues/WAVE de convergence, idéalement en asynchrone et 0 HITL.
- Git distant est la source de vérité durable pour le code, les décisions et les preuves de livraison ; les états d'exécution doivent être persistants et réconciliables.

## 2. Modèle opérationnel WAVE (priorité élevée, 09/10/2026)

1. Une **WAVE** est une liste d'issues à traiter.
2. Une **issue** contient une liste de tâches et ses propres critères d'acceptation (AC).
3. Une issue est traitée lorsque toutes ses tâches sont terminées et que ses AC sont atteints.
4. Après interruption, reprendre à la **dernière tâche non terminée** ; ne pas recommencer les tâches déjà acquises.
5. Éviter les boucles infinies : une issue **AMBER** peut être acceptée pour terminer la WAVE, avec reprise/convergence dans une WAVE suivante. AMBER n'équivaut pas à conformité complète.
6. Chercher une qualité minimale suffisante pour terminer la WAVE et évaluer l'ensemble ; ne pas attendre la perfection à chaque issue.
7. La revue GPT de fin de WAVE juge la conformité à l'intention globale et crée/priorise les corrections. Ne pas bloquer systématiquement l'exécution sur des reviewers par issue.
8. La WAVE en cours continue pendant la préparation asynchrone des WAVE de convergence ; celles-ci rejoignent la queue.

## 3. Décisions et arbitrages historiques

| Date | Décision / intention | Statut au 09/10 | Provenance à réconcilier |
|---|---|---|---|
| 19/09 | Continuité par commit + push + SHA distant vérifié ; conserver le travail livré malgré la perte d'un run | Actif | Conversations Axon du 19/09 ; Git |
| 20/09 | Collector déterministe permanent → snapshots factuels ; Analyzer LLM événementiel → diagnostic ; Recovery Controller → actions contrôlées | Actif | Conversations du 20/09 ; `tvnv/Axon-stabilizer` |
| 20/09 | Consolider Axon S, Axon C et Git ; ignorer les runs abandonnés pour éviter le bruit | Actif, à étendre aux autres sources | Conversations du 20/09 |
| 23–24/09 | 0 HITL pour reprise nominale, routage standard sans pin manuel, reviewer non bloquant ; pas de replay d'ACTOR livré | Actif | Issues historiques #390/#402/#403/#404 |
| 24/09 | Mettre en pause l'autonomie directe Axon S Stabilizer et prioriser Evidence Store déterministe dans `tvnv/Axon-stabilizer` | Décision historique, partiellement remplacée par la séparation des rôles du 07/10 | Conversations du 24/09 |
| 27/09 | Stabilizer peut réparer Axon C mais pas les projets métier ; Git distant reste le point de reprise | Actif | Conversations du 27/09 |
| 01/10 | Les agents doivent publier un résumé final dans leur issue de canal `tvnv/axon-orchestrator` | Actif | Règle de gouvernance des canaux |
| 03–04/10 | Secrets runtime via Infisical, éviter la duplication dans Railway ; Evidence Store multi-source | Cible active, implémentation incomplète à l'époque | `tvnv/Axon-stabilizer` #40/#51 ; `tvnv/axon-execution-mcp` #502 |
| 06/10 | Reviewer par issue inutile en mode WAVE ; revue indépendante GPT au niveau WAVE | Actif | Conversations du 06/10 |
| 07/10 | Axon C exécute les WAVE ; Axon S corrige Axon C ; priorité au canal GPT → Axon C persistant | Actif | Conversations du 07/10 ; `tvnv/axon-orchestrator` |
| 08/10 | Le stabilizer doit diagnostiquer, corriger et relancer une WAVE bloquée sans attendre un prompt HITL | Actif | REX OpenCode NUC du 07–08/10 |
| 09/10 | Simplicité WAVE → issues → tasks → AC ; AMBER accepté et reprise task-level ; validation finale GPT | **Dernier arbitrage prioritaire** | Conversations du 09/10 |
| 09/10 | Snapshots périodiques 2–3 fois/jour, pas à chaque WAVE ; paramètres globaux mutualisés par gateway, sans doublons entre serveurs | Cible | Conversation du 09/10 |

## 4. Invariants pour la revue de code

### Continuité / idempotence
- Une livraison fonctionnelle acquise ne doit pas être rejouée ; la reprise se fait sur le travail restant.
- Chaque handoff durable s'appuie sur un commit poussé et un SHA distant vérifiable ; aucun état local non commité ne doit être considéré comme acquis.
- Réconcilier les états WAVE/ACTOR obsolètes sans déclencher un replay accidentel.
- Un redémarrage/déploiement d'Axon C ne doit pas laisser une WAVE définitivement bloquée ; reprise automatique contrôlée, avec procédure en cas d'échec et flag de désactivation si nécessaire.
- Le suivi d'avancement doit être déterministe, sans confondre une erreur d'observabilité avec l'échec du travail fonctionnel.

### Livraison / Git
- `functional_delivery_sha` désigne le commit fonctionnel ; les modifications `.axon/**` sont du bookkeeping, pas une livraison métier.
- Les branches `dev` et `main` sont les branches pérennes visées pour `tvnv/axon-execution-mcp` ; nettoyage des branches éphémères après livraison.
- Les commits exclusivement consacrés aux capsules `.axon/**` ne devraient pas déclencher de builds Railway/Vercel inutiles.
- Le merge sur `dev` peut être automatisé pour éviter les stalls ; les règles de promotion `main` restent à qualifier selon le dépôt. **Ne pas généraliser** la règle Echoline (main = HITL publication) à Axon.

### Stabilizer / observabilité
- Collector et snapshots : déterministes, traçables, multi-sources, à provenance et horodatage explicites.
- Le LLM ne doit pas assurer le polling continu ni exécuter directement des commandes dangereuses : diagnostic et plan, puis contrôleur de reprise vérifiable.
- La supervision doit utiliser les API Axon disponibles ; éviter de dépendre de requêtes SQL directes pour les diagnostics courants.
- Une absence de preuve ou un `config_error` ne doit pas être présenté comme preuve d'échec fonctionnel.
- L'interface HITL doit présenter une timeline compacte, filtrable par source, avec événements de deux lignes maximum et signalement des stalls.

### Routing / ressources
- Santé, quota et capacité du provider avant optimisation du coût ; FREE → ULTRA_LOW_COST → LOW_COST → STANDARD comme principe historique.
- Optimiser le coût des tokens en cache et les modèles gratuits, mais **ne jamais sacrifier la continuité** pour une économie marginale.
- Les règles de routage horaire et de peak hours doivent être observables et testées en usage réel.
- Le reviewer non exploité ne doit pas consommer des tokens sans valeur ajoutée.
- L'exclusion historique de Claude/Anthropic concerne les routes nominales Axon ; Claude utilisé hors routage comme assistance de stabilisation est une exception historique à clarifier, non une autorisation implicite dans le resolver.

### Canal et autonomie GPT
- Le protocole de canal utilise REQUEST → ACK → WORKING → RESULT, avec `request_id` idempotent et résumé final, y compris en cas de BLOCKED.
- La queue d'issues `tvnv/axon-orchestrator` est un canal de transport/audit, **pas** un duplicata de l'état d'exécution Axon C.
- GPT doit pouvoir persister le diagnostic et les issues de convergence, y compris depuis une tâche planifiée ; les restrictions d'écriture en exécution planifiée restent un blocage à démontrer/résoudre.
- La revue GPT s'appuie sur Git, WAVE, issues, preuves d'usage et intentions historisées ; un simple contrôle statique ne suffit pas.

## 5. Retours d'expérience (REX)

| Période | Observation | Conséquence recherchée |
|---|---|---|
| 19–24/09 | Perte de continuité d'un run alors que Git reste durable ; ACTOR `RUNNING` obsolète bloque des claims | Reprise depuis état durable, sans replay des livraisons |
| 23/09 | 71 cycles `wake→lease→claim→resume→release` sans doublon ; mais risque de retries infinis | Ajouter détection de futilité et bornage des reprises |
| 24/09 | Des commits `.axon/**` ont été confondus avec livraisons fonctionnelles | Séparer SHA fonctionnel et capsules |
| 01–04/10 | Des sources Git/Provider/Railway vides ou en `config_error` produisent de faux signaux | Evidence Store multi-source, confiance et provenance explicites |
| 03/10 | Un `agent_error` pouvait écraser le verdict réel | Priorité à la réconciliation d'état et au résultat observable |
| 06/10 | Reviewers par issue coûteux et peu exploités | Déplacer la revue indépendante au niveau WAVE |
| 07–08/10 | Le stabilizer OpenCode NUC ne suit pas seul les WAVE longues ; PR parfois non mergées avant rappel HITL | Watchdog, merge dev autorisé, diagnostic/fix/reprise automatiques |
| 08–09/10 | Le coût de validation dépasse le coût de développement ; qualité des modèles jugée suffisante | Cristalliser les intentions et AC, renforcer la revue fonctionnelle |
| 09/10 | Axon qualifie mal le travail mais peut qualifier déterministiquement l'avancement | Découpler état d'avancement, qualité minimale et conformité finale GPT |
| 09/10 | Une tâche planifiée GPT lit Git mais l'écriture d'issues/commentaires semble échouer selon le contexte | Tester les canaux de persistance et documenter les permissions réelles |

## 6. Critères de revue indépendante GPT

La revue de fin de WAVE doit répondre, preuves à l'appui :

1. **Continuité** : la WAVE progresse-t-elle jusqu'à un état terminal malgré les stalls, quotas, déploiements et reprises ?
2. **Avancement** : pour chaque issue, les tasks terminées et les AC sont-ils identifiables ? Une issue AMBER a-t-elle un reliquat explicite ?
3. **Non-régression** : aucune task/ACTOR déjà livré n'a-t-il été rejoué ? Les SHA fonctionnels correspondent-ils aux commits réellement mergés ?
4. **Intentions** : le comportement livré respecte-t-il l'intention globale, y compris quand la conformité locale des issues semble GREEN ?
5. **Observabilité** : les verdicts sont-ils soutenus par des preuves multi-sources, sans faux négatifs causés par la collecte ?
6. **Autonomie** : le système peut-il corriger/reprendre sans prompt HITL ; si non, quel blocage persistant empêche la reprise ?
7. **Convergence** : quelles nouvelles issues, avec AC testables et priorité, doivent rejoindre la queue sans interrompre la WAVE en cours ?

**Sortie attendue** : `wave_id`, SHA de référence, issues et tasks, état terminal, preuves, écarts par rapport aux intentions, sévérité, proposition d'issues de convergence, décisions nécessitant HITL. Ne pas déclarer GREEN sur simple absence d'erreur.

## 7. Provenance et niveau de confiance

- **P1 — Intention explicite utilisateur retrouvée** : dates et formulations restituées à partir de résumés de conversations, particulièrement 19–27/09 et 06–09/10. Confiance élevée sur le sens, pas sur la citation verbatim.
- **P2 — Synthèse de mémoire compressée** : historiques des repos, issues, incidents et pratiques. Confiance moyenne ; peut omettre des révisions ultérieures.
- **P3 — Interprétation structurante** : regroupement en invariants, AC de revue et statut « actif ». À valider par usage et arbitrages plus récents.
- **Non effectué lors de cet export** : lecture exhaustive des fils d'origine, vérification des issues/commits GitHub, validation de l'état déployé, publication dans Git.

## 8. Incertitudes / arbitrages à réconcilier

1. **Rôle d'Axon S** : ancienne cible S→Stabilizer→C vs décision récente C exécuteur unique et S correcteur. La seconde prévaut pour l'exécution des WAVE ; les responsabilités détaillées de remédiation restent à vérifier.
2. **Acceptation AMBER** : seuil minimal de qualité, preuves requises, et traduction en état terminal Axon C non spécifiés formellement.
3. **Issue terminée vs AMBER** : « toutes tasks et AC atteints » définit la clôture conforme ; AMBER doit rester une sortie bornée avec dette reportée, pas une fausse clôture conforme.
4. **Promotions `main`** : distinguer autorisations propres à Axon C, Axon-stabilizer et Echoline ; aucune règle universelle de merge ne peut être inférée.
5. **Claude** : exclusion du routing nominal et usage ponctuel en stabilisation externe à expliciter.
6. **Gateway / queue** : emplacement exact des paramètres globaux, politique de déduplication et contrat de transport à vérifier dans le code.
7. **Persistance GPT planifiée** : capacités de création/modification/commentaire GitHub non démontrées de manière fiable depuis une tâche planifiée.
8. **Snapshots** : cible 2–3 fois par jour, à confirmer dans la configuration effective ; la fréquence de polling temps réel est distincte.
9. **Provenance** : les liens profonds vers fils/commits/PR manquent ; compléter avant de traiter ce registre comme une spécification contractuelle exhaustive.

## 9. Règles de maintenance de ce registre

- Ce document est un **snapshot daté des intentions**, pas une projection automatique de l'état du code.
- Ajouter les nouvelles décisions avec date, source et statut (`proposée`, `active`, `remplacée`, `abandonnée`).
- Ne jamais effacer silencieusement une décision ancienne : indiquer `remplacée par`.
- Distinguer clairement **intention**, **preuve d'implémentation**, **résultat de test** et **hypothèse**.
- Ne pas réécrire les intentions à chaque WAVE ; mettre à jour à cadence maîtrisée et à chaque nouvel arbitrage explicite.
- En cas de contradiction, préférer la décision explicite la plus récente ; signaler les ambiguïtés à l'HITL plutôt que les résoudre par invention.

## 10. Arbitrage du 10/10/2026 — WAVE courtes, enchaînement autonome et revue de convergence

**Statut : actif — décision explicite HITL du 10/10/2026.** Cette section prévaut sur les formulations antérieures qui associaient la continuité à une WAVE longue ou qui réservaient toute revue indépendante à GPT.

### Intention

Remplacer les WAVE longues par des **WAVE courtes et cohérentes fonctionnellement**, avec une **revue indépendante portant sur le même périmètre fonctionnel**. Conserver la continuité d'exécution autrefois obtenue par une WAVE longue grâce à l'**enchaînement autonome et fiable des WAVE** dans la queue Axon C.

### Règles

1. **Lotissement fonctionnel** : le Planner sélectionne le plus petit ensemble d'issues permettant une livraison et une revue fonctionnelle significatives. Aucun nombre fixe d'issues n'est prescrit ; éviter la fragmentation artificielle et les lots hétérogènes.
2. **Continuité inter-WAVE** : lorsqu'une WAVE se termine, Axon C démarre automatiquement la suivante disponible sans attendre une review, un nouveau prompt ni une décision HITL. La queue doit pouvoir être alimentée en avance ; les reprises après erreur/redémarrage doivent éviter doublons et replay de livraisons.
3. **Reviewer indépendant** : revue au niveau de la WAVE terminée, à partir du registre des intentions, des AC, du code Git et des résultats observables. Privilégier un **modèle gratuit** compte tenu du coût élevé en tokens et en temps des reviews.
4. **Parallélisme** : la review de WAVE N peut s'exécuter pendant WAVE N+1. Échec, indisponibilité, timeout ou verdict AMBER du reviewer **ne bloquent jamais** l'enchaînement nominal.
5. **Convergence intermédiaire** : le reviewer identifie les écarts à la cible connue ; le Planner déduplique, priorise et place les corrections pertinentes dans les WAVE suivantes, sans interrompre la WAVE active. Une review partielle exploitable a de la valeur.
6. **GPT + HITL** : checkpoints périodiques pour revoir les écarts résiduels, interpréter les ambiguïtés et faire évoluer la cible. GPT peut reprendre une review manquée ou insuffisante ; le reviewer ne crée pas seul de nouvelles exigences métier.
7. **Simplicité** : pas de sur-ingénierie des traces ni de gate supplémentaire. Le code Git reste la preuve principale de livraison ; le registre est la référence d'intention.

### Critères d'acceptation fonctionnels

- Une succession de WAVE courtes progresse sans intervention HITL, y compris si la review précédente est lente ou échoue.
- Chaque WAVE correspond à un objectif fonctionnel explicite, dont le résultat peut être confronté aux intentions et AC.
- Les écarts de review peuvent devenir des issues correctives dédupliquées, insérées dans la queue sans bloquer le flux.
- Les livraisons acquises ne sont pas rejouées après une interruption ; les états sont réconciliés.
- La prochaine revue GPT + HITL peut constater les écarts restants et ajuster la cible, sans dépendre du succès systématique des reviewers.

### Mesure de réussite

**Continuité** : capacité à enchaîner durablement les WAVE sans HITL, et non durée d'une WAVE isolée. **Convergence** : diminution des écarts fonctionnels résiduels entre deux checkpoints GPT + HITL, plutôt que nombre de remarques du reviewer. **Coût** : privilégier les modèles gratuits, sans sacrifier la continuité.

### Impact sur les règles historiques

- §1 et §2 : la revue GPT de fin de WAVE devient un recours et un checkpoint de convergence globale ; la revue indépendante par agent peut être systématisée à l'échelle de la WAVE, mais reste consultative et non bloquante.
- §3 (06/10) : la suppression des reviewers **par issue** reste valable ; elle n'implique pas la suppression des reviewers **par WAVE**.
- §6 : les critères de revue indépendante s'appliquent aussi au reviewer agent, à proportion des preuves disponibles ; GPT conserve la responsabilité de la revue globale avec HITL.
- Le présent arbitrage décrit une **cible**, pas une affirmation d'implémentation ou de smoke réussi.

## 11. Arbitrage du 10/10/2026 — Synchronisation et cohérence pour le NEXT

**Statut : actif — décision HITL explicite du 10/10/2026. Priorité prochaine itération.** Référence de mise en œuvre : `tvnv/axon-execution-mcp#604`.

### Intention

L'asynchronisme entre WAVE est une **propriété recherchée**, pas une anomalie. L'ordre de terminaison n'a pas à suivre l'ordre d'insertion ou la priorité. L'enjeu est la **synchronisation des livraisons et la cohérence fonctionnelle de la prochaine WAVE (NEXT)** : exécution asynchrone → réconciliation Git/états acquis → revue de cohérence → NEXT autonome.

### Invariants

1. **Git source de vérité** : au moment de construire et réclamer NEXT, réconcilier branche distante, SHA fonctionnels acquis, merges, issues et dépendances ; ne jamais planifier sur un état périmé sans revalidation.
2. **Cohérence du lot** : NEXT regroupe des issues courtes et fonctionnellement compatibles, avec AC et dépendances explicites ; ne pas confondre priorité et ordre obligatoire de terminalisation.
3. **Concurrence sans blocage global** : autoriser WAVE indépendantes en parallèle ; ne coordonner que les mutations/dépendances réellement conflictuelles. Une review lente ou AMBER ne bloque pas l'exécution.
4. **Réconciliation avant replay** : si une autre WAVE a déjà livré le besoin, skip/reconcile sans dupliquer ; en cas de conflit réel, produire une correction bornée ou une escalade HITL pour toute modification de cible.
5. **Reviewer consultatif** : revue indépendante MiMo/OpenCode au niveau WAVE, asynchrone et non bloquante ; écarts prouvés upsertés puis réinjectés dans NEXT. Respecter le plafond de deux générations de convergence de #598.
6. **Autorité humaine** : l'IA analyse, propose et exécute dans le cadre défini ; elle ne change ni l'intention ni la responsabilité décisionnelle humaine.

### Critères de validation par usage

- Des WAVE terminent dans un ordre différent sans perte ni replay de livraisons.
- Le planner compose NEXT à partir d'un état Git/queue réconcilié et de dépendances vérifiées.
- Une livraison parallèle devenue suffisante entraîne skip/reconcile de l'item obsolète.
- Les conflits réels sont détectés sans bloquer les WAVE indépendantes.
- NEXT est insérée et poursuivie de manière autonome, sans attendre le reviewer ni l'HITL.

### REX déclencheur

Smoke C1/C2/C3 du 10/10 : C2 et C3 `WAVE_DELIVERED` tandis que C1 conservait #602 `QUEUED`. Cette différence d'ordre est **compatible avec la cible asynchrone** ; elle ne suffit pas à qualifier un défaut d'ordonnancement. La validation porte sur la cohérence des changements acquis lors de l'enchaînement et sur la capacité à préparer NEXT.

**Statut d'implémentation : cible à développer et valider par smoke réel ; aucune conformité présumée.**


## 11. REX du 10/10/2026 — CHK autonome ponctuel du supervisor Stabilizer

**Statut : intention active ; efficacité observée ponctuellement, continuité non encore démontrée.**

Un CHK avec un modèle autonome en mode superviseur semble suffire à débloquer et relancer une WAVE (REX utilisateur). Ne pas confondre cette observation avec une preuve de fiabilité répétée.

### Architecture cible

- Axon-stabilizer possède le watchdog persistant et la surveillance déterministe ; Axon C reste l'unique exécuteur des WAVE.
- Cible de polling externe **20 minutes**, configurable ; cette décision remplace la cadence 10 minutes de la proposition précédente pour ce contrôle, sans imposer de modifier d'autres boucles internes.
- Si doute sur le progrès réel, déclencher **un CHK ponctuel par modèle autonome** en mode supervision ; ne pas maintenir un agent LLM permanent.
- Blocage confirmé : diagnostic, correction bornée si autorisée, relance idempotente de la WAVE existante ; vérifier le progrès, puis revenir au polling.
- Préserver les commits/SHA fonctionnels acquis, éviter les doublons et distinguer inférence longue légitime d'un stall. Le superviseur ne prend aucune décision réservée à l'HITL.

### AC de validation par usage

1. Watchdog indépendant des sessions OpenCode/ChatGPT, redémarrable, avec lease unique et état persistant.
2. En fonctionnement normal, les CHK ne consomment pas d'inférence LLM ; l'agent n'est invoqué que sur doute ou anomalie.
3. Sur une WAVE bloquée, CHK → diagnostic → correction éventuelle → relance → preuve de reprise, sans duplication de WAVE ni replay de livraison.
4. Plusieurs WAVE courtes s'enchaînent automatiquement après au moins un blocage/recovery, sans HITL technique injustifié.
5. Le succès d'un CHK ponctuel n'est pas assimilé à la preuve de continuité autonome tant que le smoke multi-WAVE n'est pas GREEN.

Références : `tvnv/axon-stabilizer#72`, `#36` ; `tvnv/axon-execution-mcp#595`.

## 12. Arbitrage du 10/10/2026 — Reviewer stateless sur livraison fonctionnelle vérifiable

**Statut : actif, décision HITL explicite du 10/10/2026.** Cette section **remplace la condition temporelle de déclenchement** « après WAVE terminée » du §10 et des issues #598/#596 ; elle ne supprime pas la granularité fonctionnelle WAVE, le plafond de convergence ou la revue globale GPT + HITL.

### Finalité et frontière d'autorité
Le reviewer est un accélérateur facultatif de convergence, non un prérequis de livraison ou d'enchaînement. Il aide à libérer la disponibilité HITL pour exercer jugement, contrôle et décision à une granularité supérieure. L'IA ne décide jamais de la cible, ne modifie pas le registre d'intentions et ne se substitue pas à l'arbitrage humain.

### Contrat
1. **Déclencheur déterministe** : une livraison fonctionnelle sur un périmètre cohérent de WAVE est prête à revoir dès que son `functional_delivery_sha` est vérifié dans Git distant, que la mission/AC et la version d'intention sont identifiables et que les preuves disponibles sont accessibles. Une WAVE peut rester `RUNNING` ; ne pas attendre `WAVE_DELIVERED`.
2. **Snapshot immuable et idempotence** : clé logique `(repository, périmètre WAVE, functional_sha, intent/AC version)`. Relire ce snapshot, jamais un HEAD mutable ; un restart/tick concurrent ne produit pas deux reviews identiques.
3. **Stateless et indépendant** : reviewer sans mémoire conversationnelle requise, alimenté par Git, registre canonique, prompt_snapshot, AC, tests/smokes et faits observables ; privilégier modèle gratuit sain/disponible.
4. **Verdicts fondés sur preuve** : distinguer PASS, FAIL, NOT_VERIFIED, INDETERMINATE et sévérité ; un GREEN ACTOR, une WAVE_DELIVERED ou une absence d'erreur ne prouvent pas la conformité.
5. **Aucun gate** : timeout, AMBER, indisponibilité ou findings n'interrompent ni ACTOR, ni queue, ni planner, ni WAVE suivante ; l'observabilité elle-même n'est pas un prérequis d'exécution.
6. **Convergence bornée** : findings prouvés upsertés sans doublon puis consommés par le Wave Planner #597 après réconciliation Git/queue/backlog ; au plus deux générations de convergence par lignée selon #598. Pas de boucle reviewer-fix privée, pas de nouvelle exigence métier inventée.
7. **Validation par usage** : reviewer peut examiner #603 alors que C1/#602 est encore QUEUED ; démontrer idempotence sur restart, non-blocage lors d'échec reviewer, conservation du SHA revu malgré HEAD avancé, et injection autonome des findings dans NEXT.

**Références** : `tvnv/axon-execution-mcp#598`, `#596`, `#597`, `#604`. Les anciennes formulations « revue de fin de WAVE » demeurent historiques mais ne régissent plus le déclenchement.


## Décision d'architecture — Queue corrective REST et worker NUC (11/10/2026)

**Autorité HITL :** objectif 0 intervention humaine dans le cycle courant de remédiation, sans transférer la responsabilité de décision stratégique à l'IA. Validation par usage réel.

- **Détection** : `axon-stabilizer` conserve la propriété exclusive du watchdog déterministe et qualifie les incidents WAVE ; Axon C est l'exécuteur observé/corrigé, pas la source des missions correctives.
- **Queue** : table PostgreSQL persistante `corrective_jobs` dans `axon-stabilizer`, exposée par une API REST authentifiée (claim atomique, heartbeat/lease, result, status), idempotence par incident et récupération après crash. Pas de nouveau service de queue ni d'orchestrateur.
- **Exécution** : worker batch permanent sur NUC/WSL2, supervisé par `systemd`, polling HTTPS sortant vers l'API, exécution non interactive d'OpenCode CLI pour diagnostic/fix/validation/reprise ; aucune dépendance SSH entrant Railway→NUC.
- **Bornage** : ne pas interrompre une inférence réellement active, ne pas dupliquer les WAVE ni rejouer les livraisons acquises ; conserver les missions et leurs preuves durables ; déploiement et promotion seulement après validation par usage.
- **Panne Stabilizer** : aucune détection ni création de nouvelle mission pendant son indisponibilité ; c'est une limite V1 acceptée, sans second détecteur ni mécanisme autonome de secours ajouté. Les missions déjà persistées reprennent quand l'API redevient accessible.
- **Critère de convergence** : smoke réel incident → watchdog → PostgreSQL/API REST → worker NUC → OpenCode → RESULT → vérification/reprise WAVE, sans HITL. Démarrage Windows/WSL2 et veille hôte à vérifier.

**Issues d'implémentation :** `tvnv/axon-stabilizer#75` (queue/API) puis `#76` (worker NUC) ; watchdog existant `#36/#72`.


## 9. Actualisation canonique — 14/10/2026

> Cette section prévaut sur les arbitrages historiques contradictoires de l'export du 09/10. Elle décrit les **intentions de gouvernance**, non une preuve de conformité technique.

### Pilotage et exécution
- **GPT + HITL** détiennent la définition de l'intention, la sélection des issues, les AC, la composition de lots de WAVE fonctionnellement cohérents et indépendants, l'autorisation d'admission, la réconciliation des issues et la décision de livraison `main`.
- **Axon C** est le cadre d'exécution stateless et borné : planner de tasks au sein des issues, WAVE, reprise, queue et exécution des lots autorisés. Axon ne choisit pas seul le backlog ni les lots fonctionnels.
- **Axon S / Stabilizer OpenCode** surveille déterministement, diagnostique, répare Axon C et relance sans devenir un exécuteur concurrent du travail métier. Les contrôles périodiques sont découplés des décisions LLM.
- **Validation par usage réel** : code, tests, merge et statut WAVE ne suffisent pas toujours ; ne pas imposer de smoke fictif ou de preuves impossibles. Clôturer lorsque les AC et le besoin sont satisfaits, sans défaut concret résiduel.

### Orchestration de lots WAVE — décision du 14/10 (#632)
- Une queue persistante de **lots de WAVE** contient le mandat GPT/HITL et une liste immuable de WAVE indépendantes. L'admission est explicite ; le dispatcher lance les WAVE admissibles en parallèle avec contrôle des chevauchements d'issues et des périmètres d'écriture, sans altérer la queue séquentielle existante.
- Un worker déterministe observe les états canoniques ; la barrière n'est franchie que lorsque **toutes** les WAVE sont terminales `DELIVERED` ou `DONE_WITH_ISSUES`. Une WAVE lancée avec issue `QUEUED` demeure `RUNNING`. Les états inconnus n'autorisent pas la revue.
- **Une seule revue fonctionnelle consolidée par cycle**, READ-ONLY et non bloquante, compare intention, AC, diffs/SHA et preuves. Après correction, une **nouvelle revue** examine le code corrigé ; les anciens findings ne sont pas recyclés.
- Les findings actionnables déclenchent des WAVE de convergence ciblées, durables et idempotentes. **Deux cycles correctifs maximum** par lot ; au-delà, retour `NEEDS_HITL` à GPT + HITL. Les lots indépendants continuent sans blocage global.
- L'unité de revue est le **lot fonctionnel**, pas l'issue isolée ; aucun reviewer automatique systématique par issue. La revue technique ciblée reste possible.
- Le parallélisme est un levier de délai/ressources lorsque les sujets sont indépendants ; environ quatre sujets simultanés restent une limite pratique de pilotage humain, non une limite technique universelle.

### États, preuves et responsabilité
- États WAVE calculés **sans IA** : avant lancement `QUEUED` ; après lancement `RUNNING` tant qu'une issue est active ou en attente ; `DELIVERED` si toutes DONE ; `DONE_WITH_ISSUES` si plus aucun travail actif et au moins une issue BLOCKED/FAILED.
- Distinguer livraison technique, verdict de revue, validation fonctionnelle et promotion `main`. Conserver SHA fonctionnel, traces, transitions, `review_ref`, cycles et `RESULT` dans `tvnv/axon-orchestrator#2` ; Git demeure la source durable du code.
- Les issues GitHub et leurs AC sont **réconciliées par GPT**, pas automatiquement par le reviewer ; supprimer les doublons et ne pas rejouer les acquis.

### État observé au 14/10 — non confondre avec intention
- `tvnv/axon-execution-mcp#632` : deux WAVE de convergence livrées (`batch-ceeb87525d9d4c04bbd2d9669f2951c6`, `batch-a4b05d706f92418288b19dda2489ec7c`) ; HEAD `dev` observé `093f32caba2ccd50950ee4bc4620ab9dcb10f7b3` ; F1 nouvelle revue, F2 idempotence corrective et F3 dispatch parallèle corrigés dans le code.
- **Statut fonctionnel AMBER** : validation par usage d'un lot réel multi-WAVE et de la chaîne revue/convergence encore à démontrer ; issue #632 rouverte pour ce reliquat, sans troisième cycle correctif automatique.
- Liens de gouvernance : https://github.com/tvnv/axon-execution-mcp/issues/632 et https://github.com/tvnv/axon-orchestrator/issues/2 .


## Décision propriétaire — 16/12/2026 — AXON-PR-LIFECYCLE-MANAGEMENT / ZERO ORPHAN PR

**Statut : APPROVED (intention), UNASSESSED (conformité runtime).** Réalisation et critères : [Execution #923](https://github.com/tvnv/axon-execution-mcp/issues/923), parent #740, continuation #741 ; Stabilizer V2 #98, gouvernance Orchestrator #42. Ce texte ajoute une intention, pas une autorisation de déploiement.

- Toute PR Axon a une identité durable (repo/PR/head SHA/mission/WAVE/intent), un responsable effectif et une prochaine action. Réconciliation obligatoire à chaque fin WAVE et mission, sur évolution CI/revue/HEAD et par watchdog existant. Production First : pas de blocage global des WAVE indépendantes par l'intégration.
- Dispositions terminales : MERGED sous mandat et preuves/gates exacts, CLOSED_SUPERSEDED après comparaison du delta complet et référence à la livraison acquise, CLOSED_REJECTED avec motif et artefacts conservés. Une PR ouverte n'est pas terminale ; transfert exceptionnel uniquement après ACK natif et durable d'un responsable concret, budget autorisé résiduel, échéance, lease/fence, preuve et action suivante. Jamais de remise à zéro budgétaire ou de transfert implicite.
- Axon C conserve autorité mission/budget ; réutiliser Stabilizer permanent/Corrective Worker et Evidence Store, pas de nouveau moteur/service. Mandat étranger actif : préserver, coordonner au propriétaire ; pas d'écriture concurrente. Échec de transfert = résidu explicite PARTIAL/BLOCKED et incident durable, pas de SUCCESS fictif ; charge indépendante continue.
- Convergence ≤3 cycles fonctionnels par lignée, deux reprises max, aucun R4, 0 HITL nominal. Diagnostic après 2h sans progrès et priorité après 24h ouvertes (seuils initiaux configurables, sans assimilation âge/stall). KPI zéro PR orpheline, zéro PR >24h sans décision, couverture owner et budget de stabilisation. Qualifier en DEV par usage réel, y compris crash, supersession, PR RED et docs AMBER ; aucune mutation PROD ni nouveau lancement par cette décision.

## Décision propriétaire — 16/12/2026 — SYBIL / Mission Continuity & Stability

**Statut : APPROVED (intention et positionnement), UNASSESSED (couverture fonctionnelle complète).** Rattachement : Orchestrator #42, Stabilizer INT-S-001 / #79 ; Execution #740/#741 (continuité native) et #923 (ZERO ORPHAN PR). Ce pivot de nom et de responsabilité ne crée aucun nouveau composant ni mandat runtime.

**Définition : SYBIL désigne le Stabilizer d'Axon, la fonction agentique transverse qui garantit la continuité et la stabilité de la mission autonome, de son admission jusqu'à sa clôture effective.** AXON orchestre la mission. SYBIL en garantit la continuité et la stabilité. Cette garantie est un objectif contractuel vérifiable dans le périmètre et les limites du mandat, non une promesse d'infaillibilité.

- Positionnement différenciant : un agent de production est responsable d'un résultat ; SYBIL est responsable de la continuité et de la stabilité du cycle de vie de la mission. Ce n'est ni un simple watchdog, ni un reviewer, ni un exécuteur métier concurrent, ni un second orchestrateur.
- SYBIL observe, qualifie les anomalies sur preuves, coordonne les corrections et reprises autorisées, préserve les acquis, budgets, réserves, échéances et propriétaires, et s'assure d'une terminalité authentique ou d'un résidu explicitement attribué et borné. Aucun rejeu, doublon, faux GREEN, renouvellement budgétaire implicite ou responsabilité orpheline.
- Continuité : travail admissible indépendant poursuivi (Production First / Maximum Execution First), enchaînement natif des WAVE sans nouveau GO ; stabilité : non-régression, réparation minimale et convergence bornée (≤3 cycles, 2 reprises maximum, aucun R4, 0 HITL nominal selon mandat). Hors mandat ou épuisement : escalade motivée et preuve, jamais contournement de gate.
- La responsabilité SYBIL est permanente sur les missions admises ; le polling reste déterministe, les agents LLM correctifs sont ponctuels, remplaçables et admis uniquement sur preuve et selon les leases/fences existants. Axon C conserve la source de vérité d'exécution et de budget ; GPT/HITL conserve l'autorité stratégique ; Gateway, Reviewer, Monitor, Evidence Store et Corrective Worker conservent leurs frontières.
- Mesurer sur usage réel : taux de missions menées à terminalité sans HITL subi, taux de récupération autonome, temps de récupération, reprises évitées, absence de doublon/rejeu, respect du budget et absence de livrables orphelins. Ne pas déduire la conformité de l'existence de code ou de services.
- Positionnement produit : SYBIL (Mission Continuity & Stability Agent), fonction portable à d'autres orchestrateurs via contrats/adaptateurs existants ; aucune extraction ou migration immédiate. Développement acronymique de travail proposé : *System for Yielding Bounded and Integrated Lifecycles*. L'appellation historique d'avril (bornage/verdict LLM) est conservée comme provenance, mais ne définit plus le périmètre principal de SYBIL.

**Non-actions :** documentation uniquement ; aucun renommage de dépôt/service/API, aucune nouvelle issue de réalisation, aucun changement de budget, aucune mission NUC, aucun déploiement, aucune interruption des missions en cours.
