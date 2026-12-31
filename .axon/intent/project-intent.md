# Axon — Registre canonique des intentions (v1)

## Mode d'emploi — décision du 2026-12-01, Orchestrator #42
Ce registre est le point d'entrée fonctionnel transversal. La version effective est le SHA Git du registre sur la branche d'intégration publiée (dev pour DEV, main pour release), ou le SHA explicitement fourni dans le mandat. Ne jamais utiliser un registre modifié par la PR examinée comme oracle de sa propre conformité sans décision autorisée indépendante. Le texte historique ci-dessous et les snapshots main/dev restent des sources de provenance, non des autorisations implicites. Les contradictions historiques, notamment sur le déclenchement des REVIEWER, doivent être réconciliées avec les décisions plus récentes et le mandat effectif ; aucune politique runtime n'est changée ici.

### Référentiel transverse d'architecture — AXON-ARCHITECTURE-BASELINE v0.1 → v0.5 (22–23/12/2026)

**Version canonique courante : v0.5** — [référentiel canonique documentaire v0.5](../../docs/AXON-ARCHITECTURE-BASELINE.md), intégrant le FIX final T00–T05 (découplage CORE/Gateway/Stabilizer, plafond WAVE batch, SHAs revus et fusionnés). Les versions v0.1–v0.4 restent dans l'historique Git du document.

Décision propriétaire A1–A4 : [référentiel canonique documentaire v0.1](../../docs/AXON-ARCHITECTURE-BASELINE.md), source [RESULT de cartographie](https://github.com/tvnv/axon-orchestrator/issues/12#issuecomment-7937691385) et [arbitrage M02.16](https://github.com/tvnv/axon-orchestrator/issues/12#issuecomment-7933473828). Le référentiel doit être résolu à la même branche/version Git autorisée que ce registre, puis épinglé par SHA dans le mandat agent si pertinent. Les intentions INT-AX-001@2/002@2, contrats et AC propriétaires existants restent inchangés ; le document complète leur contexte architectural sans nouvelle autorité, nouvel intent_id ou gate. CORE porte l'admission, l'autorité et la terminalité métier ; Gateway/OpenClaw attestent les faits techniques ; Evidence Store conserve les preuves indépendamment du cycle du CLI ; SYBIL arbitre les incidents et supervise la reprise. Standalone D5 temporairement isolé, inventaire réel avant migration. AMBER documentaire, activation DEV/MCP et usages non recensés UNKNOWN. M02 GELÉ RED 3/3, aucun R4 ni implémentation autorisée ; M01/NF historiques préservés. La publication documentaire ne constitue pas un GO runtime ni un changement de satisfaction des intentions.

### Index des intentions
| ID | Version effective | Intention | Provenance | Lifecycle | Satisfaction |
|---|---|---|---|---|---|
| INT-AX-001 | 2 | Continuité autonome des missions et WAVE, sans rejeu des acquis | historique ci-dessous ; [#740](https://github.com/tvnv/axon-execution-mcp/issues/740), [#741](https://github.com/tvnv/axon-execution-mcp/issues/741) | ACTIVE | UNASSESSED |
| INT-S-001 | source | Stabilisation et reprise vérifiée dans le mandat | [registre S](https://github.com/tvnv/axon-stabilizer/blob/dev/docs/INTENT_REGISTRY.md), [#79](https://github.com/tvnv/axon-stabilizer/issues/79) | APPROVED | UNASSESSED |
| INT-AX-002 | 2 | Pilotage fonctionnel et revue indépendante sur preuves | historique ci-dessous ; [#34](https://github.com/tvnv/axon-orchestrator/issues/34) | ACTIVE | UNASSESSED |
| INT-AX-003 | 1 | Registre durable indépendant des conversations, utilisé en revue | décision utilisateur du 01/12 ; [#42](https://github.com/tvnv/axon-orchestrator/issues/42) | APPROVED | UNASSESSED |

| INT-AX-004 | 1 | Méthode générique d'intégration d'un environnement client legacy, qualifiée par Genbutsu | décision utilisateur 06/12/2026 ; [Axon #3](https://github.com/tvnv/Axon/issues/3) | APPROVED | UNASSESSED |

| INT-AX-005 | 1 | Gestion des cas de tests, sélection par impact et preuves réutilisables | décision propriétaire 15/12/2026 ; [Execution #905](https://github.com/tvnv/axon-execution-mcp/issues/905) | APPROVED | UNASSESSED |

### Contrats de satisfaction initiaux
- INT-AX-001 : conserver identité et preuves Git des acquis, reprise idempotente, dépendances respectées, terminalité globale démontrée ; qualification réelle DEV. Ne pas élargir le mandat PROD ni les budgets.
- INT-S-001 : consulter la source déléguée et sa version exacte ; ne pas recopier ni remplacer ses décisions D1–D5. Une suspicion n'est pas une panne ; reprise vérifiée, fencing, intervention unique, pas de faux GREEN.
- INT-AX-002 : revue indépendante du SHA distant et des AC applicables, respect des invariants, écarts actionnables, distinction preuves manquantes/défauts ; pas de mutation par un reviewer read-only. Ne crée ni nouveau déclencheur ni nouveau gate runtime.
- INT-AX-003 : registre versionné, références stables, agents qui l'utilisent en cadrage et revue, traçabilité du SHA du registre et de la livraison ; MCP/Monitor/Studio restent à réaliser selon #42.

- INT-AX-004 : owner fonctionnel HITL, pilotage GPT. Persister V0 avant exécution, intégrer un premier environnement legacy sans dégrader ses contrats ni substituer Axon à l'orchestration métier, mesurer les KPI et corriger la méthode sur observations prouvées. V1 distingue écarts méthode/Axon/client, limites et périmètre réellement qualifié. Réutiliser INT-AX-001/002/003 et skills existants ; politique de routage standard, <=3 revues, 0 HITL nominal de développement. Préserver frontières de confidentialité et autorisations client ; validation réelle différée si mandat distinct. Référence normative de méthode : [V0 au SHA 17205ab](https://github.com/tvnv/Axon/blob/17205abf2c5d01ab34b3c2c5446fa115469cc8ab/knowledge/AXON_LEGACY_INTEGRATION.md). Aucune supersession des intentions existantes, aucun mandat runtime ou PROD, aucune donnée client dans ce registre.

### Arbitrage transversal du 05/12/2026 — Stability First / Availability First / Monitor Before Assurance

Décision explicite HITL (conversation « Analyse fonctionnelle PR 48 », puis mandat GO GITHUB du 06/12/2026). Owner fonctionnel : HITL, pilotage GPT. Périmètre : Axon Execution et OpenCode MCP Gateway, DEV mono-développeur/mono-utilisateur sur NUC ; aucun élargissement à PROD, multi-tenant ou haute disponibilité distribuée.

Cet arbitrage précise INT-AX-001 et INT-AX-002, sans créer une intention concurrente ; INT-AX-003 reste la référence de gouvernance. INT-AX-001 et INT-AX-002 passent en v2 ; lifecycle ACTIVE, satisfaction UNASSESSED. Les contrats v1 et INT-S-001 restent applicables dans leur mandat ; les anciennes priorités incompatibles pour DEV NUC sont supplantées par cet arbitrage, sans réécriture de l'historique.

| Priorité | Exigences |
|---|---|
| P0 | Disponibilité effective du NUC, exécution/enchaînement des missions, préservation des travaux, récupération bornée sans rejeu des acquis |
| P1 | Restitution fiable, observabilité, diagnostic et pilotage |
| P2 | Risque de dépense API incontrôlée, écritures concurrentes sur un workspace, confinement avancé, tant que les critères fonctionnels et le pilotage HITL ne sont pas maîtrisés |
| Hors périmètre | Garanties propres aux architectures distribuées, multi-tenant ou haute disponibilité |

**Contrat d'admission d'une protection bloquante.** Exiger un risque fonctionnel concret, un critère mesurable et explicite, une justification proportionnée au DEV NUC, une visibilité dans Monitor (cause, état, périmètre), une action de résolution automatique ou HITL accessible, et une sortie bornée du blocage. À défaut : P2, observation/alerte et diagnostic, sans nouveau blocage automatique. Une suspicion seule ne justifie pas un blocage global ; une absence de preuve requise n'est cependant pas une preuve de conformité. Évaluer les protections elles-mêmes comme sources de faux positifs, coût, complexité et indisponibilité. Préférer les primitives existantes et le plus petit changement utile.

**Invariants et limites.** Genbutsu First ; 0 HITL nominal, reprise en main exceptionnelle pour arbitrage explicite ou risque matériel. Ne pas supprimer de travaux, autoriser une dépense, outrepasser un paid gate/budget/mandat, relâcher un WRITE encore actif ou désactiver une protection existante par interprétation de ce texte. Toute modification opérationnelle exige un mandat distinct et des critères appropriés. DEV ≠ PROD. Aucun nouveau gate, trigger, watchdog ou droit runtime créé par cette décision.

**Revue ACTOR/REVIEWER/FIX.** Partir du contrat fonctionnel et du SHA indépendant ; distinguer défaut concret, hypothèse et preuve manquante. Ne pas imposer de garanties supplémentaires ni de NO-GO pour une hypothèse non qualifiée ; reporter les écarts non bloquants en P2, réutiliser les acquis et limiter les corrections au delta utile. Ne jamais déclarer GREEN si une preuve obligatoire manque. Validation par usage pour le comportement runtime ; convergence bornée conformément au mandat.

**AC de cible (non attestés par cette documentation).** (1) récupération bornée et disponibilité observable, (2) travaux conservés et aucun rejeu involontaire, (3) protections bloquantes avec contrat explicite et pilotage HITL exceptionnel, (4) revue proportionnée aux AC et preuves, (5) pour [Gateway PR #48](https://github.com/tvnv/opencode-mcp-gateway/pull/48), libération effective des réservations historiques a519e2e et 010f092 après résolution du risque WRITE, deux missions successives réussies, absence de réapparition après redémarrage. Ces preuves relèvent d'un mandat opérationnel séparé ; aucune qualification runtime présumée.

### INT-AX-005 v1 — AXON-TEST-CASE-MANAGEMENT (15/12/2026)
Owner fonctionnel : propriétaire HITL ; pilotage GPT. DEV NUC mono-utilisateur, Simple First, Production First, Genbutsu First, 0 HITL nominal. Générer normalement les tests; ne pas rejouer sans impact ou justification. Contrat normatif délégué : [Execution #905](https://github.com/tvnv/axon-execution-mcp/issues/905), W1–W6 et AC1–AC12. Réutiliser pytest nodeid, S01–S19 et L1/L2/L3; classification T0–T6 et criticité P0/P1/P2, cycle création→qualification→preuve→rejeu sélectif→maintenance. Preuves durables avec SHA source, empreintes et environnement; REUSED distinct de PASS, invalidation conservatrice, revue indépendante. Maintenance incrémentale hebdomadaire proposée KEEP/MERGE/UPDATE/ARCHIVE/DELETE; suppression uniquement motivée et couverture préservée; campagne exhaustive distincte. KPI temps/tokens/rejeux et régressions mesurés avant/après.
Supersession partielle explicite de [#182](https://github.com/tvnv/axon-execution-mcp/issues/182) : ni suppression par défaut faute de KEEP ni validation HITL systématique de conservation. Réutiliser #104/#199/#211/#212 sans réintroduire gate systématique écarté par #339; préserver contrats de revue et protections autorisées effectives. Dépendances INT-AX-001/002/003. Aucun nouveau moteur si primitives suffisantes. Cette décision ne constitue ni preuve de satisfaction ni admission, modification runtime, CI, merge de code, dépense ou déploiement. Mandat opérationnel ultérieur distinct; préserver missions actives et invariants budget/WRITE/paid gate/terminalité/continuité.

### Réconciliation propriétaire — 23/12/2026 — FIX final T00–T05 et référentiel v0.5

**Statut** : référence documentaire et registre d'intentions alignés sur le référentiel v0.5 ; `INT-AX-001@2` et `INT-AX-002@2` restent ACTIVE / UNASSESSED, sans changement de version, d'autorité, de gate ou de politique runtime. Aucun déploiement, aucun budget, paid gate fermé, aucun R4. Convergence ≤ 3. J1–J3 restent **NOT TESTED / UNKNOWN** ; aucun GREEN fonctionnel déclaré.

**Oracle indépendant de la revue** : ce registre @ `e008118fd2b8b44ede3ef536976c3be3b72d83ab` (v2, `INT-AX-001@2` / `INT-AX-002@2`).

| Composant | Base | SHA revu indépendamment (read-only) | SHA fusionné | PR |
|---|---|---|---|---|
| CORE | `110cf837c955ad0c47500299525c4d0a0655a14c` | `dc77f20357316861343a6d105353467ce899a906` | `3daaeb7438547c0f19f45453e29a5268c9bc2fd5` | #1007 |
| Gateway | `15667d72484e619826b218159a50eab2d92937e7` | `df1ed37ceb8e4d0f515dae7b6458d295585f7903` | `d305ed5080e39b4c8f30eeeaac6cbf27ad2462e1` | #83 |
| Stabilizer | `aaeea2a06a33a716c36a6faa51e931b51658c10e` | `7275389f2fc5a48546d1aa7500aac544a6e7e29e` | `600013b6f09fe515559661c20d8edc7598ab8ff4` | #133 |

**Verdicts** : PASS structurel sur SHAs exacts avec findings non bloquants consignés dans les PR (CORE P2 ; Gateway P3). Baselines v0.5 intégrées : CORE dev `3daaeb74`, Gateway main `d305ed50`, OpenClaw dev `00d1cb0e`, Stabilizer main `600013b6`, Orchestrator dev `87b8220d` (le présent commit documentaire ne modifie pas les baselines). Détail des mesures, tests et limites dans `docs/AXON-ARCHITECTURE-BASELINE.md` v0.5. Les PASS pré-merge historiques de T00–T05 n'ont pas été retrouvés et ne sont pas présumés.

### Décision propriétaire — 29/12/2026 — SIMPLIFY FIRST intégré au développement (DEBT CONTAINMENT)

**Statut : APPROVED / application DEV aux prochains mandats ; satisfaction par usage UNASSESSED.** Précise INT-AX-001@2 (continuité), INT-AX-002@2 (pilotage et revue indépendante) et INT-AX-005@1 (tests par impact), sans nouvel intent_id, nouvelle autorité, gate ni changement d'AC contractuel. Références : M01 du 20–21/12, T00–T05 du 22–23/12 (architecture v0.5), [audit du 29/12](https://github.com/tvnv/axon-orchestrator/issues/12#issuecomment-8167664841) et [addendum REX](https://github.com/tvnv/axon-orchestrator/issues/12#issuecomment-8167753688). Le volume de Python ajouté après v0.5 (+12 137 lignes nettes hors tests/scripts dans quatre dépôts audités) signale une réaccumulation à analyser, pas une mesure directe de dette ni un défaut de toute ligne nouvelle. Le refactoring précédent a laissé des résidus ; ne pas rejouer ses acquis.

**Principe :** à capacité fonctionnelle équivalente, retenir la solution la plus simple à maintenir. La continuité et les AC fonctionnels priment. Aucune recherche de perfection, aucune réduction de lignes pour elle-même et aucun refactoring général imposé. Une nouvelle capacité peut justifier de nouveaux modules ou états. Distinguer complexité nécessaire, dette existante, dette induite par le delta et hypothèse non prouvée.

**Application dans le processus existant (pas de nouvelles étapes ni rôles) :**
- **GPT / cadrage :** formuler l'intention et le résultat attendu à l'échelle humaine (WAVE), pas une solution technique présupposée. Identifier le parcours réel, les responsabilités D1–D6, les AC et exclusions ; transmettre un seul mandat, pas une liste de mécanismes à ajouter. Choisir le parcours adapté à la disponibilité HITL.
- **ACTOR / FIX :** dans l'analyse normale du delta, chercher d'abord le mécanisme canonique et les consommateurs réels ; préférer supprimer le chemin obsolète prouvé, réutiliser, puis modifier ; créer seulement si le besoin n'est pas couvert. Préserver les usages et preuves acquis, limiter les changements au besoin. Pour une modification structurante, expliquer brièvement dans le RESULT ce qui est supprimé/réutilisé/modifié/ajouté et pourquoi un ajout est nécessaire. Ne pas retirer une protection, un consommateur ou un contrat sans preuve et autorisation applicable.
- **REVIEWER :** sur le SHA distant exact et l'oracle indépendant, vérifier la fonction et le delta architectural : responsabilité propriétaire, éventuel chemin concurrent, complexité induite et réutilisation, preuve contre la régression. Un défaut fonctionnel ou risque concret lié au mandat suit le verdict et la correction existants ; une hypothèse, dette historique ou opportunité non bloquante reste un finding distinct, jamais un nouveau motif automatique de RED ou de reprise. Aucun contrôle systématique supplémentaire, aucune prolongation pour surqualité. Un GREEN valable sur SHA/périmètre termine la revue ; ne pas rouvrir les acquis.
- **Restitution GPT / WAVE :** consolider la qualité au niveau de la capacité fonctionnelle et du delta, pas chaque micro-tâche. Exploiter les RESULT, preuves Git/CI et REX existants ; distinguer livrée, intégrée et qualifiée. Ne pas ajouter de format de persistance, second moteur de revue, agent qualité ou store. Si pertinent, une ligne descriptive « Simplification : réutilisé / supprimé / modifié / ajouté (raison) ; dette résiduelle » suffit dans le RESULT existant.

**Deux temporalités :** (1) Gateway direct pour intégration, infrastructure ou FIX rapide, généralement moins d'une heure avec HITL disponible ; (2) CORE WAVE pour mission longue, 0 HITL nominal, consolidation GPT à la revue prévue, convergence R0–R2 indicative (écart à trois => diagnostic, pas un blocage automatique). OpenClaw découpe les tâches techniques si utile ; la WAVE reste l'unité fonctionnelle humaine. Les deux parcours partagent les primitives techniques existantes, sans créer un second orchestrateur WAVE. CORE conserve l'autorité métier mission/WAVE ; Gateway transporte et atteste les faits techniques, OpenClaw adapte l'exécution, SYBIL supervise/arbitre les incidents et Evidence Store conserve les preuves.

**Pilotage et qualification Genbutsu (non bloquants) :** sur les prochains mandats autorisés, réutiliser les preuves et diffs Git pour observer, à périmètre comparable, volume du code, multiplicité des chemins/duplications par capacité, régressions liées aux FIX et interventions HITL par WAVE. Comparer au référentiel post-T00–T05 et au delta du 29/12, sans seuil arbitraire ni objectif de suppression, ni nouveau scan global. Qualifier lors d'un prochain FIX court Gateway et d'une prochaine WAVE CORE réellement prévus : provenance du registre utilisé, preuve de réutilisation/simplification ou justification d'ajout, revue des AC et du delta, RESULT et qualité d'usage. Consolider les constats via le REX/GitHub existant, puis ajuster si nécessaire ; aucun lancement dédié à la seule mesure. Suivi dans [UF13 Orchestrator #42](https://github.com/tvnv/axon-orchestrator/issues/42), réutilisation de [UF14 #5](https://github.com/tvnv/axon-orchestrator/issues/5) pour les méthodes et [Execution #905](https://github.com/tvnv/axon-execution-mcp/issues/905) pour les oracles existants.

**Limites :** pas de modification du runtime, de déploiement, de permission, de paid gate, de budget, de seuil ou de scheduling par cette décision ; aucun changement des mandats déjà lancés/pinnés (notamment SYBIL), aucun rejeu, aucune relance concurrente. Les évolutions de code restent sous leurs mandats habituels. La publication documentaire est une implémentation de la règle de travail, non une preuve qu'un agent l'a exécutée ni un verdict GREEN de qualité.

### Maintenance et revue
Chaque nouvelle entrée porte ID stable, version, objectif, périmètre/exclusions, owner, AC, invariants, provenance, dépendances, décision datée, supersession et références preuves/issues. Lifecycle distinct de satisfaction : PROPOSED/APPROVED/ACTIVE/PAUSED/SUPERSEDED/ABANDONED et UNASSESSED/PARTIAL/SATISFIED/REGRESSED/BLOCKED. Ajouter les décisions avec provenance, préserver l'historique Git, ne pas inventer d'approbation. Une modification d'intention nécessite mandat explicite ; une intention ne constitue pas autorisation de merge, dépense ou déploiement. Aucun secret ni donnée client dans ce dépôt public.

Avant revue : identifier les intentions et AC pertinents, épingler SHA du registre indépendant et SHA de livraison ; comparer contrat, diff, tests et preuves de comportement. Restituer matrice intention/AC/preuve/verdict (PASS/FAIL/NOT TESTED), anomalies et résidu. Pas de GREEN fonctionnel si oracle requis inaccessible, conflit matériel non résolu ou preuve obligatoire absente ; signaler BLOCKED/AMBER et poursuivre l'analyse technique utile. Ne pas rouvrir les acquis sans risque concret. SUCCESS technique ne vaut pas SATISFIED. Aucun nouveau contrôle de lancement ou déclenchement automatique de revue par ce document.

### Sources historiques à réconcilier
- main : blob f136828973fceee23e62b7406ad42ea6a9af675a ([historique main](https://github.com/tvnv/axon-orchestrator/blob/main/.axon/intent/project-intent.md)).
- dev : blob dc787731aa5ed959a601cc33eeb71af56c3da399, reproduit intégralement ci-dessous.
- Les deux versions divergent : inventaire exhaustif et arbitrage des contradictions restent ouverts dans #42 ; aucune décision ancienne n'est silencieusement promue.

---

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


## 11. Arbitrage du 10/10/2026 — stabilisation MiMo avant benchmark

**Statut : actif — décision explicite HITL du 10/10/2026.** Complète le §10 et prévaut sur les choix de reviewer antérieurs pendant la stabilisation.

### Décision
Stabiliser le processus de revue indépendante et de convergence avec **MiMo V2.6 Flash comme reviewer par défaut**. Reporter tout benchmark comparatif des modèles jusqu'à la stabilité démontrée du processus. Ce choix est temporaire, pas une preuve de supériorité générale.

### Boucle cible
WAVE courte fonctionnelle → revue indépendante MiMo asynchrone et non bloquante → findings publiés dans le canal → upsert dédupliqué des issues → planner → WAVE corrective suivante sans HITL systématique.

### Règles
- Reviewer strictement read-only : aucun code, commit, merge, PR, issue ou WAVE modifié/lancé ; seule publication du RESULT dans le canal autorisé.
- Oracle : registre d'intentions versionné, AC complètes des issues, code et SHA Git, tests et preuves d'usage réel. Les AC des items WAVE ne réduisent pas silencieusement celles des issues.
- Findings différenciés : RED reproduit, AMBER hypothèse/risque ou preuve incomplète, GREEN démontré. WAVE_DELIVERED ne vaut pas validation fonctionnelle.
- Planner : ingestion, déduplication, priorisation et réinjection des écarts dans la queue. Le reviewer ne redéfinit pas les exigences métier.
- La revue reste asynchrone et non bloquante ; son échec, délai ou verdict ne retarde pas la WAVE suivante.
- GPT + HITL : checkpoints globaux et arbitrages d'intentions ; promotion main soumise à HITL.

### Critères de stabilité préalables au benchmark
Plusieurs cycles consécutifs revue → publication → upsert → planner → WAVE corrective fonctionnent sans HITL injustifiée, findings perdus ou dupliqués, violation read-only ni confusion entre livraison et conformité. Vérifier par usage réel continuité et convergence. Aucun seuil chiffré inventé.

### Benchmark ultérieur
Une fois le processus stabilisé, comparer les modèles sur un protocole identique et des périmètres/SHA comparables : détection, preuves, reproductibilité, faux positifs, respect du rôle, délai et coût. Ne pas détourner la phase actuelle vers un benchmark exploratoire.

### REX de référence
Revue MiMo V2.6 Flash du 10/10/2026 sur les WAVE #599/#507 et #595/#600, publiée dans tvnv/axon-orchestrator#12 : respect du rôle read-only, deux défauts P0 détectés malgré des livraisons GREEN (F-01 perte de relance après crash ; F-04 incohérence terminale). Preuve ponctuelle d'utilité, pas benchmark définitif. Issues de convergence existantes mises à jour.


## 12/10/2026 — Revue planifiée par lot de WAVE (décision HITL active, prévaut sur les déclenchements par WAVE/SHA)

La granularité d'exécution est la WAVE courte ; la granularité de revue est un **lot fonctionnel significatif de plusieurs WAVE**, défini **en amont par le planner** avec issues, intentions et AC. Le reviewer se déclenche **une seule fois après la terminaison de toutes les WAVE du lot**, y compris états terminaux partiels/STOPPED/FAILED, sans réinitialiser les issues. Les livraisons acquises restent prouvées par Git. Les WAVE suivantes ne sont jamais bloquées par une revue lente ou indisponible. Revue transverse des interactions et de la convergence globale ; findings sourcés réinjectés dans le planner en lots correctifs. Pas de reviewer par issue, ni revue automatique par petite WAVE ou SHA RUNNING. Cette décision remplace explicitement les règles contraires des 10–11/10, sans effacer leur historique. REX : coût de compréhension du code quasi constant par revue, donc amortir sur un lot d'issues significatif. Mesurer temps/tokens par lot et progression fonctionnelle réellement obtenue. Cible à valider par smoke réel ; aucune implémentation présumée.


## 12/10/2026 — Architecture cible : intention fonctionnelle et reviewer piloté par GPT + HITL (PRÉVAUT)

**Une intention = une fonctionnalité à développer**, avec résultat attendu et critères d'acceptation. Le Wave Planner constitue par intention un **lot cohérent de WAVE de développement**, composé d'issues contribuant à cette fonctionnalité ; les WAVE sont des unités techniques courtes, autonomes et reprises sans réinitialiser les états. Le lot est une unité de planification fonctionnelle, non un regroupement opportuniste d'issues ni un nombre fixe de WAVE. Git reste SoT des livraisons ; la progression fonctionnelle relève des issues, pas de WAVE_DELIVERED.

**Changement d'architecture : Axon ne déclenche aucune revue automatique.** Ni fin d'issue, ni fin de WAVE, ni SHA acquis, ni fin de lot ne provoquent de reviewer. La revue fonctionnelle est un **outil de pilotage activé à la demande par GPT + HITL**, généralement sur une fonctionnalité développée, lorsque son enjeu et son ROI le justifient. GPT + HITL choisissent le moment, le périmètre et exploitent les résultats ; une validation fonctionnelle en usage peut suivre et reste distincte. Le reviewer est strictement read-only et consultatif : il ne modifie ni code, ni intentions, ni issues, ni queue, et ne lance aucune WAVE. Les corrections décidées par GPT + HITL rejoignent le backlog et sont exécutées par le moteur Axon ordinaire.

**Frontière des responsabilités :** Axon = développement autonome continu, lotissement par intention, réconciliation et livraison ; GPT + HITL = pilotage de la convergence, décisions de revue, validation et arbitrage fonctionnel. L'ancien reviewer par issue reste désactivé ; aucune nouvelle review queue auto-déclenchée ou boucle reviewer→planner→reviewer ne doit être introduite. Le reviewer indisponible ne bloque aucune WAVE.

**Critères d'acceptation architecture :** (1) deux intentions distinctes produisent deux lots fonctionnels cohérents ; (2) le planner enchaîne les WAVE sans aucune revue automatique ; (3) la fin d'un lot ne déclenche aucun job reviewer ; (4) GPT + HITL peuvent demander une revue ciblée et exploiter ses constats ; (5) aucune correction autonome n'est créée par le reviewer ; (6) validation en usage séparée de la revue. Les anciennes règles de revue automatique après WAVE, SHA ou lot, et leurs AC, sont explicitement **supplantées** par la présente décision. Décision de cible, pas preuve d'implémentation ni de smoke réussi.


## 12/10/2026 — Frontière définitive : Axon exécute, GPT + HITL pilotent (PRÉVAUT)

**Axon reste un cadre d'exécution autonome au service d'un pilotage GPT + HITL.** Le pilotage GPT + HITL définit intentions, priorités, lots de WAVE, périmètres des issues et critères de contrôle. Le **planner automatique Axon est un planner d'exécution**, non un planner de lotissement fonctionnel : il découpe, ordonnance, coordonne et reprend les travaux confiés, sans inventer de nouvelles intentions ni agréger opportunément des issues sans lien. Certaines issues sont indépendantes et n'appellent aucun lot fonctionnel commun.

Les **revues sont des outils de pilotage ciblés, cadrés et sollicités par GPT + HITL**, notamment sur quelques issues clés et structurantes. Revue fonctionnelle (intention, comportement, intégration) et revue technique (architecture, qualité du code, robustesse) sont possibles, selon le risque et la valeur attendue. Elles ne sont pas systématiques. Aucune fin d'issue, WAVE, lot ou livraison SHA ne déclenche de revue automatique. Le reviewer reste consultatif et read-only ; seul GPT + HITL décide de l'exploitation des findings et des WAVE correctives. La validation fonctionnelle en usage est distincte.

**Contrat d'exécution :** Axon assure continuité, code, livraison, reprise et réconciliation dans le mandat reçu. Il remonte les écarts et les résultats pour arbitrage au niveau pilotage, sans bloquer les travaux indépendants. Les issues représentent la progression fonctionnelle ; WAVE_DELIVERED est un état technique. Ce principe prévaut sur toute description antérieure d'un Wave Planner choisissant autonomement des lots stratégiques depuis le backlog ou déclenchant une boucle de revue/convergence autonome.

**AC de cible :** (1) lot de WAVE défini par GPT + HITL et exécuté par Axon ; (2) issues sans lien non regroupées artificiellement ; (3) planner Axon limité au périmètre d'exécution ; (4) revue fonctionnelle ou technique seulement à la demande GPT + HITL ; (5) absence de revue n'interrompt pas la continuité ; (6) résultats et écarts exploitables par pilotage. Décision de cible, pas preuve d'implémentation.


## 12/10/2026 — Stabilité testable : diagnostic automatique et reprise BLOCKED/FAILED (PRÉVAUT)

La finalité opérationnelle d'Axon est de **réduire la charge de supervision GPT + HITL et d'assurer une stabilité technique testable**. Axon demeure un cadre d'exécution au service du pilotage : GPT + HITL constituent les lots de WAVE cohérents et décident des revues fonctionnelles ou techniques ciblées ; Axon exécute, observe, réconcilie et récupère les incidents dans le mandat reçu.

**Deux fonctions distinctes** :
1. **Diagnostic/récupération automatique Axon + Stabilizer** sur BLOCKED, FAILED ou stall réel : reconstruire les faits (Git, issues, queue, preuves), identifier la cause, déterminer si la reprise/correction est possible sans décision de pilotage, planifier et exécuter une remédiation technique bornée, puis vérifier le retour au progrès. Réutiliser watchdog, queue corrective et worker existants. Préserver les statuts et livraisons acquis, dédupliquer, borner les retries et laisser progresser les travaux indépendants.
2. **Revue de code fonctionnelle ou technique** : outil consultatif ciblé, déclenché et cadré uniquement par GPT + HITL sur issues structurantes, intégration, risque ou qualité. Aucun reviewer de convergence produit auto-déclenché à la fin d'une WAVE, d'un lot ou sur SHA.

**Escalade** : si le diagnostic révèle une décision fonctionnelle, un changement d'intention, une correction hors mandat ou une impossibilité crédible de récupération, présenter un dossier factuel à GPT + HITL ; ne pas inventer de décision. Le résultat terminal BLOCKED/FAILED n'efface jamais les livraisons ni la progression des issues.

**Validation par usage obligatoire pour déclarer la stabilité** : injecter BLOCKED récupérable, FAILED récupérable, restart en cours de traitement, cas irrécupérable et exécutions concurrentes ; constater diagnostic sourcé, correction ou escalade pertinente, reprise effective sans HITL lorsque autorisée, absence de duplication, et poursuite des WAVE indépendantes. Répéter pour vérifier la stabilité. Mesurer récupération autonome / incidents récupérables, temps de récupération, interventions HITL et régressions. Tests PASS et états GREEN seuls ne suffisent pas. Cette décision prévaut sur toute confusion antérieure entre reviewer automatique et stabilisation technique.

## Décision propriétaire — 23/12/2026 — T05 Transversal / Urbanisation T00–T05

**Statut : APPROVED (intention et positionnement), UNASSESSED (couverture fonctionnelle complète).** Rattachement : Orchestrator #12 (GO NX), #42 (registre d'intentions), #45 (contrat d'exécution), Axon #5 (intentions), Axon #2 (WAVE). Ce pivot ne crée aucun nouveau composant ni mandat runtime.

**Définition : T05 Transversal désigne la mutualisation des composants inter-dépôts, la consolidation des contrats et helpers, et l'actualisation du référentiel architectural canonique.** L'objectif est la réduction significative de la dette technique par élimination de duplication fonctionnelle et urbanisation réelle, pas le simple déplacement de code.

- Référentiel canonique : `docs/AXON-ARCHITECTURE-BASELINE.md` v0.2 sur la branche `dev` (commit `b26b32a`). La version sur `main` (`393c769`) est redirigée vers la version canonique.
- Rôles et propriétaires: CORE (mission/état/budget/admission/terminalité), Gateway (GPT→OpenCode standalone), OpenClaw (adaptateurs/faits techniques), Stabilizer/SYBIL (supervision/récupération), Evidence Store (preuves/checkpoints indépendants).
- Modules extraits (cumulé): 13 (CORE) + 2 (Gateway) + 3 (OpenClaw) + 1 (Stabilizer) = 19 modules.
- Mesure: coding_routes.py 7084→4034 (−43,1 %), two_agent_review.py 6200→5146 (−17,0 %), gateway.py 11715→7915 (−32,4 %), 3 adaptateurs OpenClaw urbanisés (−59,2 %), recovery.py 2043→1547 (−24,3 %).
- Dette résiduelle: CodingRoutesStore (~3400 lignes), two_agent_review (5146 lignes), gateway (7915 lignes), main.py (1983 lignes), référentiel à enrichir.
- Mutualisation T05: Evidence Store indépendance préservée, contrats/clients/notifications/helpers à consolider.
- Aucun nouveau dépôt, service ou infrastructure sans nécessité démontrée.

**Non-actions :** documentation et urbanisation uniquement ; aucun déploiement, aucune mutation DB/NF, aucune modification de budget, aucune interruption des missions en cours.


## Décision propriétaire — 31/12/2026 — CFC / Context First

Le [référentiel contextuel V1](../../CONTEXT.md) fixe le modèle DEV et prévaut sur les prescriptions historiques incompatibles. Le [référentiel fonctionnel V0](../../FUNCTIONAL.md) synthétise la cible sans remplacer les intentions détaillées compatibles ; les [instructions agents](../../AGENTS.md) traduisent ces décisions en règles de développement. Budget générique bloquant et revue obligatoire exclus. Aucun changement runtime, aucun nouveau GO, conformité UNASSESSED.


## Décision propriétaire — 31/12/2026 — Skills agents composables V0

Spécialiser les instructions selon trois axes indépendants : ACTOR/REVIEWER, TASK/WAVE, DEV/DELETE/CONVERGENCE. GPT compose le mandat ; revue optionnelle. Référence : [AGENTS.md](../../AGENTS.md) et [skills](../../skills). Aucun moteur, registre runtime, rôle logiciel ou gate supplémentaire. Qualification en usage réel UNASSESSED.
