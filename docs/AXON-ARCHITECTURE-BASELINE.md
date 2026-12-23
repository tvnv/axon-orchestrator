# AXON — Architecture Baseline (v0.1)

> Document canonique unique. Source de vérité pour l'urbanisation et l'appropriation HITL/agents.
> Version: 0.1 — 2026-12-23
> Baselines intégrées: CORE dev `f2d2c564`, Gateway main `ea84a24`, OpenClaw dev `f8839456`, Stabilizer main `0a92d30`, Orchestrator dev `3f78b0a4`.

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
- `coding_routes.py` (4034 lignes) — persistance, sélection, administration des routes
- `coding_route_health.py` — santé/cooldown (extrait)
- `coding_route_candidates.py` — candidats/sélection (extrait)
- `coding_route_deadlines.py` — calcul des délais (extrait)
- `coding_route_pool.py` — pool/quota/evidence (extrait)
- `coding_route_routing.py` — routing/probe (extrait)
- `coding_route_validation.py` — validation/decode (extrait)
- `coding_route_misc.py` / `misc2.py` — helpers purs (extraits)
- `coding_route_qualification.py` — qualification OpenRouter (extrait, fusionné avec #1003)
- `coding_route_resolution.py` — résolution des candidats (extrait)
- `two_agent_review.py` (5146 lignes) — protocole, revue, convergence, FIX
- `two_agent_review_json.py` — helpers JSON/verdict (extrait)
- `two_agent_review_prompts.py` — prompts/lock (extrait)
- `execution_register.py` — WAVE, protocol, monitoring, admin
- `protocol_queue.py` — file d'attente protocolaire
- `store.py` — stockage durable

### Gateway (opencode-mcp-gateway/)
- `gateway.py` (7915 lignes) — serveur MCP, lancement, suivi, notifications
- `gateway_routing_helpers.py` — routing/admission (extrait)
- `gateway_attempt_helpers.py` — attempt/trace (extrait)
- `run_store.py` — stockage des runs
- `run_schema.py` — schéma SQL

### OpenClaw (axon-openclaw/app/)
- `opencode_client.py` (1038 lignes) — adaptateur OpenCode
- `opencode_adapter_helpers.py` — helpers purs (extrait)
- `openclaw_client.py` (400 lignes) — adaptateur OpenClaw
- `openclaw_adapter_helpers.py` — helpers purs (extrait)
- `kilo_client.py` (554 lignes) — adaptateur Kilo
- `kilo_adapter_helpers.py` — helpers purs (extrait)
- `orchestrator.py` — dispatch et failover
- `main.py` (1983 lignes) — serveur HTTP, routes

### Stabilizer (axon-stabilizer/src/axon_stabilizer/)
- `recovery.py` (1547 lignes) — récupération, procédures
- `recovery_helpers.py` — helpers purs (extrait)
- `independent_supervision.py` — supervision indépendante (SYBIL)
- `wave.py` (2451 lignes) — WAVE, convergence, batch
- `detection_api.py` (1583 lignes) — détection
- `incident_admission.py` (1399 lignes) — admission incidents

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

## 5. Dette technique résiduelle

### CORE
- `CodingRoutesStore` (persistance/admin, ~3400 lignes) dans `coding_routes.py`
- `two_agent_review.py` (5146 lignes: protocol class, capsule, repair)
- `execution_register.py`, `protocol_queue.py`, `store.py` (monolithes)

### Gateway
- `gateway.py` (7915 lignes: notification, artifact, run store, process management)

### OpenClaw
- `main.py` (1983 lignes)
- `openclaw_client.py` (400 lignes, classe restante)
- `kilo_client.py` (554 lignes, classe restante)

### Stabilizer
- `wave.py` (2451 lignes)
- `detection_api.py` (1583 lignes)
- `independent_supervision.py` (1156 lignes)

### Transversal
- Evidence Store: duplication potentielle à vérifier
- Contrats et clients: à mutualiser
- Notifications: à consolider
- Référentiel architectural: ce document (v0.1)

## 6. Statut T00–T05

| Lot | Statut | Mesure |
|---|---|---|
| T00 | En cours | Baseline mesurée, duplication identifiée |
| T01 | En cours | Gateway: 11715 → 7915 lignes (−32,4 %) |
| T02 | En cours | CORE: coding_routes 7084 → 4034 (−43,1 %), two_agent_review 6200 → 5146 (−17,0 %) |
| T03 | En cours | Mutualisation: modules extraits, re-exports |
| T04 | En cours | OpenClaw: 3 adapters urbanisés, Stabilizer: recovery extraite |
| T05 | En cours | Ce document (v0.1), référentiel actualisé |

## 7. Règles d'urbanisation (rappel)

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
