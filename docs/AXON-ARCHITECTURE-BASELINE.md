# AXON — Architecture Baseline v0.5

**Statut : référentiel canonique documentaire — v0.5 (réconcilié dev + main, FIX T00–T05 final intégré).**
**Complétude documentaire : AMBER · Qualification opérationnelle DEV/MCP : UNKNOWN · M02 : GELÉ RED 3/3.**
**Baselines intégrées (v0.5):** CORE dev `3daaeb7438547c0f19f45453e29a5268c9bc2fd5`, Gateway main `d305ed5080e39b4c8f30eeeaac6cbf27ad2462e1`, OpenClaw dev `00d1cb0ecf5fdff9fcb138fb7cfbf1937c185fa4`, Stabilizer main `600013b6f09fe515559661c20d8edc7598ab8ff4`, Orchestrator dev `87b8220dbbb31e76fb76945983f6d4e84c1e3406`.

## Décisions de validation GPT/HITL — 22/12/2026 (A1–A4, préservées)

| Décision | Validation |
|---|---|
| A1 — Emplacement | Ce document, sur la branche d'intégration d'Orchestrator, est le référentiel transverse d'architecture opérationnelle Axon. Il est indexé depuis le registre canonique des intentions. Le document historique `tvnv/Axon:knowledge/AXON_MCP_ARCHITECTURE.md` reste le référentiel distinct du partage de connaissances MCP ; pas de duplication. |
| A2 — Standalone D5 | Conserver temporairement les usages directs Gateway, explicitement isolés des missions sous autorité CORE. Identifier les consommateurs réels et qualifier leur migration avant tout retrait. Ne pas inventer de rattachement CORE ni considérer un appel direct comme preuve d'un mandat CORE. |
| A3 — Autorité et preuves | CORE porte les décisions fonctionnelles et l'admission canonique ; Gateway/OpenClaw attestent les faits techniques, Evidence Store existant conserve la preuve d'origine indépendamment de la durée du CLI, SYBIL arbitre la reprise opérationnelle. Ne jamais relancer un processus pour réparer une preuve. Les faits courants sont ordonnés causalement ; le budget historique est non renouvelable. |
| A4 — Gouvernance | Versionner ce référentiel avec ses sources SHA, distinguer AS-IS, TO-BE, écarts, décisions et hypothèses ; le référencer dans l'Intent Registry et les mandats des agents. Les zones UNKNOWN et l'AMBER documentaire demeurent visibles jusqu'à preuve. |

Source du relevé v0.1 : [RESULT READ_ONLY du 22/12/2026](https://github.com/tvnv/axon-orchestrator/issues/12#issuecomment-7937691385). A1–A4 sont une décision documentaire, pas une attestation de conformité du runtime ni une autorisation de lancer, merger des candidats M02, déployer, modifier des budgets ou engager une implémentation. M01 et NF historiques sont préservés ; aucun R4.

## 1. Rôles et propriétaires

| Composant | Rôle | Propriétaire |
|---|---|---|
| **CORE** (axon-execution-mcp) | Mission, état, budget, admission, terminalité, WAVE | Autorité métier unique |
| **Gateway** (opencode-mcp-gateway) | GPT→OpenCode standalone: lancement, identité, suivi, RESULT/notifications | Indépendant de CORE/SYBIL |
| **OpenClaw** | Adaptateurs d'exécution CORE, faits techniques | Transport + adaptateurs |
| **Stabilizer** (axon-stabilizer) | Supervision, récupération, arbitre SYBIL | Indépendant (via Gateway ou CLI direct) |
| **Orchestrator** | Gouvernance, coordination, registre d'intentions | Coordination |
| **Evidence Store** | Preuves et checkpoints | Indépendant de CORE/Gateway runtime |

### Règles de propriété
- CORE est propriétaire unique des décisions métier, états, budgets, admission et terminalité.
- SYBIL (Stabilizer) est arbitre de la récupération des incidents.
- Gateway est standalone: pas de dépendance CORE/SYBIL pour les secours.
- OpenCode Stabilizer lancé par Gateway ou CLI direct (CLI indépendant de Gateway).
- Evidence Store: preuves et checkpoints, non autorité métier.

## 2. Organisation du code par domaines

### CORE (axon-execution-mcp/services/execution/)
- `time_utils.py` (15 l.) — horloge UTC canonique, feuille sans dépendance (T02)
- `coding_routes.py` (3199 l.) — API durable et orchestration des routes; compose les mixins ci-dessous
- `coding_route_runtime.py` (49 l.) — seam runtime feuille pour les mixins store et l'horloge/connexion (FIX T00–T05 final)
- `coding_route_store_selection.py` — lecture sélection/usage/coûts-verts (MOVE T02)
- `coding_route_store_orphans.py` — réconciliation des compteurs orphelins (MOVE T02)
- `coding_route_store_incidents.py` — reclassification d'incidents (MOVE T02)
- `coding_route_store_pin_audit.py` — audit pins/déni (MOVE T02)
- `coding_route_health.py` — santé/cooldown (extrait)
- `coding_route_candidates.py` — candidats/sélection (extrait)
- `coding_route_deadlines.py` — calcul des délais (extrait)
- `coding_route_pool.py` — pool/quota/evidence (extrait)
- `coding_route_routing.py` — routing/probe (extrait)
- `coding_route_validation.py` — validation/decode (extrait)
- `coding_route_misc.py` / `misc2.py` — helpers purs (extraits)
- `coding_route_qualification.py` — qualification OpenRouter (extrait)
- `coding_routes_qualification.py` — seeds/qualification (extrait)
- `coding_route_resolution.py` — résolution des candidats (extrait)
- `two_agent_review.py` (3668 l.) — protocole, revue, convergence, FIX; compose les mixins ci-dessous
- `two_agent_review_lifecycle.py` — cycle de vie mission, budget, skills, clôtures (MOVE T02)
- `two_agent_review_progress.py` — progression fonctionnelle et watchdog (MOVE T02)
- `two_agent_review_git.py` — vérification Git/capsule/plan (MOVE T02)
- `two_agent_review_rotation.py` — rotation de routes et no-progress (MOVE T02)
- `two_agent_review_json.py` — helpers JSON/verdict (extrait)
- `two_agent_review_prompts.py` — prompts/lock (extrait)
- `wave_primitives.py` — vocabulaire/helpers WAVE partagés (T03)
- `wave_convergence.py` — propriétaire unique `generation_within_ceiling` (T03)
- `execution_register.py` — WAVE, protocol, monitoring, admin
- `protocol_queue.py` — file d'attente protocolaire
- `protocol_queue_support.py` — primitives partagées, parseur de verdict et critères WAVE (MOVE FIX T00–T05 final)
- `protocol_queue_wave.py` — orchestration WAVE, wrappers de compatibilité `_wave_verdict`/`_wave_criteria`
- `wave_batch_queue.py` — file batch WAVE; chemin `INDETERMINATE` technique réconcilié sur `generation_within_ceiling`
- `store.py` — stockage durable

### Gateway (opencode-mcp-gateway/)
- `gateway.py` (7545 l.) — serveur MCP, lancement, suivi, notifications
- `gateway_process_signal.py` (180 l.) — identité PID, pgid, pidfd, kill borné (MOVE T01)
- `gateway_attempt_probe.py` (532 l.) — primitives feuilles stdlib d'observation processus/tentative (MOVE FIX T00–T05 final)
- `gateway_routing_helpers.py` — routing/admission (extrait)
- `gateway_attempt_helpers.py` — attempt/trace (extrait)
- `run_store.py` (3042 l.) — stockage des runs, découplé de `gateway` par adaptateur/feuille
- `run_schema.py` — schéma SQL

### OpenClaw (axon-openclaw/app/)
- `main.py` (1355 l.) — serveur HTTP, routes, modèles requête (`StartRequest`/`ContinueRequest`), orchestration
- `http_schemas.py` (124 l.) — modèles réponse pydantic (MOVE T04)
- `openclaw_state.py` (375 l.) — validation, adjudication delivery, READ model mission, projection session (MOVE T04)
- `openclaw_signals.py` (236 l.) — émission best-effort des signaux Axon (MOVE T04)
- `opencode_client.py` (1094 l.) — adaptateur OpenCode
- `opencode_adapter_helpers.py` — helpers purs (extrait)
- `openclaw_client.py` (446 l.) — adaptateur OpenClaw
- `openclaw_adapter_helpers.py` — helpers purs (extrait)
- `kilo_client.py` (582 l.) — adaptateur Kilo
- `kilo_adapter_helpers.py` — helpers purs (extrait)
- `orchestrator.py` — dispatch et failover

### Stabilizer (axon-stabilizer/src/axon_stabilizer/)
- `recovery.py` (964 l.) — récupération, procédures; ré-exporte le contrat feuille
- `recovery_contract.py` (638 l.) — modèles, enums, codes de diagnostic, préconditions et contrat de procédure (MOVE FIX T00–T05 final)
- `recovery_helpers.py` (524 l.) — helpers purs; importe le contrat feuille sans cycle
- `wave.py` (2357 l.) — WAVE, convergence, batch
- `delivery_evidence.py` (116 l.) — lectures pures de preuve de livraison (MOVE T04)
- `detection_api.py` (1583 l.) — détection
- `incident_admission.py` (1399 l.) — admission incidents
- `independent_supervision.py` — supervision indépendante (SYBIL)
- `service.py` (2244 l.) — service HTTP/supervision

## 3. Interfaces et dépendances

### Dépendances inter-composants
```
CORE ←── OpenClaw (adaptateurs, faits techniques)
CORE ←── Gateway (standalone, pas de dépendance CORE pour secours)
Stabilizer (SYBIL) ←── Gateway (lancement, suivi)
Stabilizer (SYBIL) ←── OpenClaw (faits techniques)
Evidence Store ←── (indépendant, preuves et checkpoints)
```

### Règles d'urbanisation
1. **SIMPLIFY FIRST**: réduire la dette avant d'ajouter.
2. **DELETE FIRST**: supprimer le code inutile avant de mutualiser.
3. **REUSE FIRST**: réutiliser les primitives existantes.
4. **ROOT CAUSE FIRST**: traiter la cause, pas le symptôme.
5. Pas de façade qui laisse le monolithe intact.
6. Pas de module misc générique ni de wrapper artificiel.
7. Extraction réelle avec interfaces et dépendances explicites.
8. Sens unique des dépendances (pas de cycle).
9. Re-exports pour compatibilité ascendante.
10. Instabilité transitoire acceptée pendant la transformation.

## 4. Parcours d'exécution

### GPT → OpenCode → RESULT (Gateway standalone)
```
GPT → Gateway (MCP) → CLI OpenCode → exécution → suivi → RESULT/notifications
```

### WAVE Axon (CORE)
```
Mission → WAVE → issues → tâches → admission → exécution (OpenClaw) → terminalité
```

### Supervision (Stabilizer/SYBIL)
```
Observation → détection → diagnostic → récupération (SYBIL arbitre)
```

### Evidence (Evidence Store)
```
Preuves → checkpoints → audit (indépendant de CORE/Gateway runtime)
```

## 4bis. Evidence Store — source canonique et pinning (T05)

- **Source canonique**: `tvnv/axon-execution-mcp` `services/evidence_store/` (`contract.py`, `client.py`, `service.py`), plus `services/monitor/`.
- **Consommateur**: `tvnv/axon-orchestrator` `evidence-store/`.
- **Mécanisme**: `evidence-store/scripts/fetch-canonical.sh` matérialise les fichiers à un SHA CORE exact (pin full SHA #53) et vérifie chaque empreinte SHA-256 (`canonical.py`).
- **Artefacts dérivés**: les copies dans `evidence-store/src/evidence_store/` sont générées au build/installation et gitignorées; elles ne sont plus maintenues séparément.
- **Indépendance**: aucun appel runtime vers CORE; le service démarre avec ses artefacts installés.
- **Packaging**: wheel #54 embarque les fichiers matérialisés.
- **Mesure**: 6 implémentations maintenues → 3 (une par fichier); ~1258 lignes versionnées supprimées.

## 4ter. Décisions métier WAVE (T03, analyse sémantique)

| Décision | Propriétaire | Redondance démontrée | Disposition |
|---|---|---|---|
| Lancer ACTOR | moteur parallèle/séquentiel | aucune | KEEP |
| Lancer REVIEWER | `wave_convergence` | enregistrement/jugement répartis | KEEP |
| Déclencher FIX | parallèle (direct) / convergence (WAVE de remédiation) | effets distincts | KEEP |
| Poursuivre convergence | `wave_convergence.generation_within_ceiling` | 5 dérivations du plafond + constante redéfinie 2x | DELETE/MERGE -> 1 propriétaire |
| Reprendre | parallèle (ACTOR) / batch (notifications) | responsabilités distinctes | KEEP |
| Terminalité | CORE par moteur | 2 `_notify_wave_terminal` (ledgers distincts) | KEEP justifié |

Primitives partagées: `wave_primitives.py` (`canonical_json`, `fingerprint`, `iso_now*`, `store_now`, `parse_iso`, `BATCH_TERMINAL_STATES`, `WAVE_BARRIER_TERMINAL_STATUSES`).
Mesures: plafond 5 points de décision → 1; définitions de constante 2 → 1; fonctions dupliquées 6 → 0. Git T03: A `63fe75c3` +95/−98, B `a38362c6` +35/−45, C `ba89da3c` +20/−8; cumul +150/−151 (net −1, mutualisation par déplacement).

## 4quater. Urbanisation CORE (T02)

- **DELETE/MOVE horloge**: la duplication délibérée `coding_routes.now()` est supprimée; `time_utils.now()` (feuille) devient l'unique propriétaire, réutilisé par `store_support` et `coding_routes`. Le cycle `store -> two_agent_review -> coding_routes` est résolu sans changer le format des instants.
- **MOVE CodingRoutesStore**: 18 méthodes réparties en 4 mixins (sélection/usage, orphelins, incidents, pins/déni). `coding_routes.py` 4068 → 3195 l. (−873, −21,5 %).
- **MOVE TwoAgentReviewProtocol**: 53 méthodes réparties en 4 mixins (cycle de vie/budget/skills, progression fonctionnelle, vérification Git, rotation no-progress). `two_agent_review.py` 5176 → 3668 l. (−1508, −29,1 %). Les méthodes émettrices d'événements, `launch` et `_budgeted_context` restent dans le module protocolaire (oracles AST préservés).
- **Compatibilité**: `psycopg`/`now` résolus au call-time dans les mixins de routes pour préserver les monkeypatches existants; re-exports dans les modules d'origine.
- Git PR #1005 (squash `110cf837`): +2627/−2411 (net +216, en-têtes/imports des nouveaux modules).
- Tests: ensemble FAILED/ERROR identique à `ba89da3c` (233 failed / 2708 passed / 37 errors, worktree séparé).

## 4quinquies. Urbanisation OpenClaw (T04)

- **MOVE main.py**: `openclaw_state.py` (validation, delivery, READ model mission, projection), `http_schemas.py` (modèles réponse), `openclaw_signals.py` (émission des événements Axon). `StartRequest`/`ContinueRequest` restent dans `main.py` (oracles structurels AST). `main.py` 2012 → 1355 l. (−657, −32,7 %).
- **Acquis T04 précédents**: helpers purs OpenCode/OpenClaw/Kilo extraits (#95); Stabilizer `recovery.py` 2043 → 1570 l. (#131) et `delivery_evidence.py` extrait de `wave.py` (#132, `wave.py` 2451 → 2357 l.).
- Git PR #96 (squash `00d1cb0`): +834/−756 (net +78). Stabilizer #132: +121/−99 (net +22).
- Tests: ensemble FAILED/ERROR identique à `f8839456` (7 failed / 25 passed).

## 4sexies. Urbanisation Gateway (T01)

- **MOVE signaux de processus**: `gateway_process_signal.py` (180 l.) isole jetons d'identité PID, pgid, pidfd et kill borné; `_kill_process_tree` reste dans `gateway.py` pour préserver les patches des tests de sécurité.
- `gateway.py`: 8238 → 7791 l. (−447, −5,4 %; cumulé 11715 → 7791, −33,5 %).
- Git PR #82 (squash `15667d7`): +299/−273 (net +26).
- Tests: ensemble FAILED identique à `ea84a24` (172 failed / 991 passed / 3 skipped).

## 4septies. Découplage final T00–T05 (FIX post-revue AMBER #1006)

**Contexte** : suite au rapport privé CORE #1006 et au RESULT de revue AMBER/PARTIAL Orchestrator #12 (`issuecomment-7978545569`), sous le GO historique unique. Aucun nouveau GO, aucun nouveau budget, FREE FIRST / paid gate fermé, aucun déploiement, aucune mutation DB/NF, aucun R4, convergence ≤ 3.

**Oracle indépendant** : `.axon/intent/project-intent.md` @ `e008118fd2b8b44ede3ef536976c3be3b72d83ab` — v2, `INT-AX-001@2` / `INT-AX-002@2` (ACTIVE / UNASSESSED).

### Revue et intégration sur SHA exact

| Composant | Base | SHA revu indépendamment (read-only) | Merge | PR | Verdict structurel |
|---|---|---|---|---|---|
| CORE | `110cf837` | `dc77f20357316861343a6d105353467ce899a906` | `3daaeb7438547c0f19f45453e29a5268c9bc2fd5` | #1007 | PASS structurel, réserves P2 non bloquantes |
| Gateway | `15667d7` | `df1ed37ceb8e4d0f515dae7b6458d295585f7903` | `d305ed5080e39b4c8f30eeeaac6cbf27ad2462e1` | #83 | PASS structurel, réserves P3 non bloquantes |
| Stabilizer | `aaeea2a` | `7275389f2fc5a48546d1aa7500aac544a6e7e29e` | `600013b6f09fe515559661c20d8edc7598ab8ff4` | #133 | PASS structurel |

Rapports de revue publiés sur chaque PR (reviewer séparé strictement read-only). Les branches temporaires sont supprimées après merge ; aucune PR/branche orpheline.

### Changements

- **CORE** : ADD seam feuille `coding_route_runtime.py` (owner enregistré par `coding_routes`, mixins store découplés) ; MOVE parseur `wave_verdict`/`wave_criteria` et constantes vers `protocol_queue_support`/`wave_primitives` avec wrappers de compatibilité ; DELETE imports inverses lazy (`coding_route_misc`, `misc2`, `resolution`, `provider_quota`, `routing_profiles`, `review_lot`, mixins store) ; FIX import manquant `go_dev_policy` ; FIX chemin batch `INDETERMINATE` technique via `wave_convergence.generation_within_ceiling`.
- **Gateway** : ADD feuille `gateway_attempt_probe.py` (stdlib seule) ; MOVE primitives processus/tentative ; `run_store` découplé de `gateway` (adaptateur enregistré + fallback feuille avec `dispatch_lease`) ; KEEP wrappers `gateway.py` injectant les globals monkeypatchables.
- **Stabilizer** : ADD feuille `recovery_contract.py` ; MOVE modèles, enums, codes, préconditions et contrat de procédure ; `recovery.py` et `recovery_helpers.py` importent le contrat sans cycle ; KEEP ré-exports complets. Corrige en outre le `NameError: _DEFAULT_PRECONDITIONS` préexistant dans `recovery_helpers.py` (7 tests e2e baseline récupérés).

### Mesures avant/après (reproductibles, méthode #1006)

| Composant | Fichiers | LOC | Arêtes charg./diff. | SCC chargement | SCC tous imports | CC cumulée | CC max | Duplications |
|---|---|---|---|---|---|---|---|---|
| CORE | 186 → 187 | 117 746 → 117 796 | 434/121 → 449/109 | `[8,3]` → `[]` | `[64,2,2]` → `[58,2,2]` | 22 883 → 22 889 | 283 | fichiers 1/2 ; AST 8/8 |
| Gateway | 23 → 24 | 21 764 → 21 895 | 24/5 → 26/4 | `[]` → `[]` | `[2]` → `[]` | 5 060 → 5 095 | 161 | 0/0 ; AST 0/0 |
| Stabilizer | 89 → 90 | 62 376 → 62 399 | 238/46 → 240/46 | `[]` → `[]` | `[6,2,2]` → `[6,2]` | 9 378 → 9 374 | 131 | 0/0 ; AST 17/19 |
| OpenClaw | 24 | 11 088 | 55/0 | `[]` | `[]` | 1 755 | 59 | 0/0 ; AST 4/4 |
| Orchestrator (`evidence-store/src` versionné) | 5 | 1 701 | 5/0 | `[]` | `[]` | 264 | 42 | 0/0 ; AST 0/0 |

CORE : 6 nœuds sortent du SCC historique 64 (`coding_route_misc`, `coding_route_resolution`, `coding_route_store_orphans`, `coding_route_store_pin_audit`, `coding_route_store_selection`, `routing_profiles`) ; le SCC historique de 58 modules subsiste et n'est pas revendiqué supprimé. Gateway supprime le cycle `gateway ↔ run_store` ; Stabilizer supprime `recovery ↔ recovery_helpers`.

### Tests et limites

- **CORE** : suites complètes `tests/ --continue-on-collection-errors` : `233 failed / 2708 passed / 59 skipped / 39 errors` → `178 failed / 2763 passed / 59 skipped / 39 errors` (56 échecs résolus, 1 test sensible au timing `test_577_reaper_exit_status_oracle` échoue dans le run complet mais PASS isolé base/après) ; erreurs de collection préexistantes inchangées. Une relance complète ultérieure a échoué par segfault natif de l'environnement (psycopg/yaml), sans logique produit attribuable.
- **Gateway** : suites complètes : `172 failed / 971 passed / 23 skipped` → `172 failed / 991 passed / 3 skipped` (20 gains, 1 échec `test_f1_startup_retry_does_not_delay_server_listening` non déterministe reproduit aussi sur la base) ; aucun nouvel échec démontré.
- **Stabilizer** : échecs `20 → 13`, aucun nouvel échec, 7 résolutions liées au `NameError` préexistant ; tests async non exécutés faute de plugin `pytest-asyncio` ; gate CI `functional-contracts` (provenance) déjà RED sur la base `aaeea2a` (mêmes 11 receipts non résolus).
- **Ciblés P1** : `review_outcome(INDETERMINATE technique, cycle=0/1, max=2)` → CONVERGING, `cycle=2` → NEEDS_HITL ; `test_rg4_review_outcome_technical_failure.py` PASS.
- **Constats non bloquants** : CORE P2 (seam monkeypatch `_wave_review_contract`, seams horloge/import directs, cas limites de type `review_outcome`, helpers hors `__all__`) ; Gateway P3 (seam `run_store._process_identity`/fallback sans Gateway, `scope` falsy).
- **Preuves manquantes** : les PASS pré-merge historiques de T00–T05 n'ont pas été retrouvés ; les revues ci-dessus portent sur les SHAs exacts listés. **J1–J3 : NOT TESTED** ; satisfaction des intentions **UNASSESSED** ; aucun GREEN fonctionnel déclaré.

## 5. Dette technique résiduelle

### CORE
- `execution_register.py`, `protocol_queue.py`, `store.py` (monolithes restants, périmètre non extrait dans cette mission)
- `coding_routes.py` (3199 l.: API durable et orchestration) et `two_agent_review.py` (3668 l.: boucle `launch` et émission d'événements)
- `CodingRoutesStore`/`TwoAgentReviewProtocol` conservent leurs responsabilités d'orchestration; mixins extraits pour les responsabilités périphériques
- SCC historique de 58 modules dans le graphe de tous imports (dont imports différés) : non traité, hors périmètre du FIX final

### Gateway
- `gateway.py` (7545 l.: notification, artifact, run store, process management)

### OpenClaw
- `main.py` (1355 l.: routes HTTP et orchestration de lancement/continuation)
- Classes clientes restantes (`opencode_client.py` 1094 l., `kilo_client.py` 582 l., `openclaw_client.py` 446 l.) — helpers purs déjà extraits

### Stabilizer
- `wave.py` (2357 l.), `detection_api.py` (1583 l.), `service.py` (2244 l.), `independent_supervision.py`
- SCC historique de 6 modules (`corrective_queue`/`incident_admission` et voisins) : non traité

### Transversal
- Contrats et clients: mutualisations résiduelles à évaluer
- Notifications: consolidation non entamée (hors périmètre prouvé)
- Référentiel architectural: ce document (v0.5)
- Zones UNKNOWN et qualification J1–J3 : différées, non mesurées

## 6. Statut T00–T05

| Lot | Statut | Mesure |
|---|---|---|
| T00 | Traité (structurel) | Baseline mesurée, duplication identifiée |
| T01 | Traité (structurel) | Gateway: `gateway.py` 11715 → 7791 l. (−33,5 %); test set identique |
| T02 | Traité (structurel) | CORE: `coding_routes.py` 4068 → 3195 (−21,5 %), `two_agent_review.py` 5176 → 3668 (−29,1 %); cycle `now()` résolu; test set identique |
| T03 | Traité (sémantique) | Décisions WAVE KEEP/DELETE/MERGE documentées; plafond 5→1; constantes 2→1; fonctions dupliquées 6→0 |
| T04 | Traité (structurel) | OpenClaw `main.py` 2012 → 1355 l.; helpers clients extraits; Stabilizer `recovery.py`/`wave.py` réduits; test sets identiques |
| T05 | Traité (structurel) | Référentiel v0.5; Evidence Store source canonique + pin SHA complet + wheel; bilan consolidé ci-dessous |
| FIX final T00–T05 | Traité (structurel) | Cycles chargement CORE `[]`, Gateway `run_store` SCC `[]`, Stabilizer SCC `[6,2]`; plafond WAVE batch réconcilié; référentiel v0.5; J1–J3 NOT TESTED |

Aucune qualification fonctionnelle GREEN n'est déclarée; J1/J2/J3 restent différées. FREE FIRST 24/7, paid fermé, aucun budget modifié, aucun déploiement/runtime activé, NF historiques préservés (c1bc, 2b94).

## 7. Bilan consolidé avant/après (T00–T05)

| Composant | Fichier/module | Avant | Après | Écart | Mesure Git |
|---|---|---|---|---|---|
| CORE | `coding_routes.py` | 4068 | 3195 | −873 (−21,5 %) | PR #1005 +2627/−2411 (net +216, nouveaux modules inclus) |
| CORE | `two_agent_review.py` | 5176 | 3668 | −1508 (−29,1 %) | idem PR #1005 |
| CORE | `time_utils.py` | 0 | 15 | +15 | ADD propriétaire unique horloge |
| Gateway | `gateway.py` | 11715 | 7791 | −3924 (−33,5 %) | PR #82 +299/−273 (net +26) |
| Gateway | `gateway_process_signal.py` | 0 | 180 | +180 | MOVE T01 |
| OpenClaw | `main.py` | 2012 | 1355 | −657 (−32,7 %) | PR #96 +834/−756 (net +78, nouveaux modules inclus) |
| OpenClaw | `opencode_client.py` | 1900 | 1094 | −806 (−42,4 %) | #95 (acquis antérieur) |
| OpenClaw | `openclaw_client.py` | 1743 | 446 | −1297 (−74,4 %) | #95 |
| OpenClaw | `kilo_client.py` | 1235 | 582 | −653 (−52,9 %) | #95 |
| Stabilizer | `recovery.py` | 2043 | 1570 | −473 (−23,2 %) | #131 + helpers |
| Stabilizer | `wave.py` | 2451 | 2357 | −94 (−3,8 %) | #132 +121/−99 (net +22) |
| Stabilizer | `delivery_evidence.py` | 0 | 116 | +116 | MOVE T04 |
| Evidence Store | implémentations maintenues | 6 | 3 | −3 | ~1258 lignes versionnées supprimées |

**Mesures non faites / limites** : les LOC et compteurs de duplication sont mesurés sur les SHAs cités; aucune mesure de performance runtime, de couverture fonctionnelle, de comportement concurrent en production ou de qualification J1–J3 n'a été produite. Les ensembles de tests FAILED/ERROR identiques constatent l'absence de régression observable sur les suites exécutées dans cet environnement (certains tests préexistants échouent pour raisons d'environnement). Aucune activation runtime, aucun déploiement, aucun changement de budget ou de gate payant.

## 8. Règles d'urbanisation (rappel)

1. SIMPLIFY FIRST: réduire la dette avant d'ajouter.
2. DELETE FIRST: supprimer le code inutile avant de mutualiser.
3. REUSE FIRST: réutiliser les primitives existantes.
4. ROOT CAUSE FIRST: traiter la cause, pas le symptôme.
5. Pas de façade qui laisse le monolithe intact.
6. Pas de module misc générique ni de wrapper artificiel.
7. Extraction réelle avec interfaces et dépendances explicites.
8. Sens unique des dépendances (pas de cycle).
9. Re-exports pour compatibilité ascendante.
10. Instabilité transitoire acceptée pendant la transformation.

---

## Provenance

- v0.1 (dev): décision documentaire A1–A4 du 22/12/2026, cartographie READ_ONLY.
- v0.1 (main, T05): cartographie structurelle et mesures.
- v0.2: réconciliation sélective — A1–A4 préservées, mesures T05 intégrées, SHA actualisés.
- v0.3: baselines intégrées, matrice des décisions WAVE T03, primitives partagées.
- v0.4: urbanisation CORE T02, OpenClaw T04, Gateway T01, bilan consolidé avant/après, SHAs à jour.
- v0.5: FIX final T00–T05 — découplage CORE/Gateway/Stabilizer, réconciliation plafond WAVE batch, revues indépendantes exactes, SHAs de merge et J1–J3 NOT TESTED.

Source du relevé v0.1 dev : [RESULT READ_ONLY du 22/12/2026](https://github.com/tvnv/axon-orchestrator/issues/12#issuecomment-7937691385).
Source du relevé T05 main : commit `d990f9e` sur main (Orchestrator).
