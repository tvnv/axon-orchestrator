# Evidence Store API v1 — contrat stable et service NUC

Implémentation du mandat [`tvnv/axon-orchestrator#45`](https://github.com/tvnv/axon-orchestrator/issues/45)
(API stable et service dédié sur le NUC), en réutilisant le stockage
canonique et les primitives de
[`tvnv/axon-execution-mcp#770`](https://github.com/tvnv/axon-execution-mcp/issues/770).

## 1. Ce que l'API est

L'Evidence Store est **la référence des points de reprise publiés** et de
leurs preuves. Axon conserve l'autorité sur l'exécution et la terminalité
métier ; l'API est un transport durable et vérifiable, pas une autorité
opérationnelle.

Un *checkpoint* est identifié par le triplet
`(tenant, environment, mission_id, step_id)` et porte :

| champ | sens |
|---|---|
| `state` | l'état confirmé du checkpoint |
| `role` | le rôle à reprendre (`ACTOR`, `REVIEWER`, `FIX`, `NONE`) |
| `session_id` | la session à reprendre |
| `sha` | le SHA exact à reprendre |
| `next_action` | l'action suivante |
| `budget_remaining_seconds` | le budget restant |
| `evidence_refs` | les références des preuves qui l'étayent |
| `lot`, `attempt` | le lot et la tentative, conservés pour l'audit |

## 2. Réutilisation du canonique — pas de second store

L'API **ne duplique rien**. Elle réutilise la couche de preuve canonique de
`tvnv/axon-execution-mcp` :

* le contrat canonique (`services/monitor/contract.py`) : le type de
  enregistrement, la normalisation, la minimisation des secrets, la règle R3
  sur les identifiants structurants, le JSON canonique, les empreintes ;
* le store canonique (`services/monitor/store.py`) : le schéma, la chaîne de
  révisions append-only, l'unicité `(record_key, fingerprint)`, les requêtes
  de lecture ;
* la table canonique `evidence_record` : **chaque checkpoint publié est une
  ligne canonique**, et chaque preuve est relue dans cette même table.

Le canonique est **épinglé par empreinte SHA-256**, pas par « la branche du
moment » :

```
tvnv/axon-execution-mcp @ 65424da5d2d0efd58887c682a978475ae3ba9e50
  (la preuve d'intégration #819 ; SHA de revue ba1cf9e84a42517354e241fa36119d407b0e47d6)
```

`scripts/fetch-canonical.sh` matérialise cette révision et vérifie les
empreintes des quatre fichiers ; `evidence_store.canonical` refuse une
copie divergente au lieu de l'utiliser silencieusement.

La seule table propre à l'API est `evidence_checkpoint_claim` : elle porte
la correspondance d'idempotence et la piste d'audit des publications. Elle
vit dans le **même fichier** que le store canonique — il n'y a pas de second
store.

## 3. Service NUC dédié, adresse stable

* processus indépendant d'Axon et du Gateway : unité systemd propre,
  `axon-evidence-store.service`, sans `Requires`/`After` sur les unités
  Axon ou Gateway ;
* adresse stable : `http://127.0.0.1:8100` (DEV NUC), configurable par
  `AXON_EVIDENCE_STORE_HOST` / `AXON_EVIDENCE_STORE_PORT` ;
* l'API reste accessible pendant un redémarrage ou une mise à jour d'Axon
  ou du Gateway ; à l'inverse une panne du NUC rend l'API indisponible
  (arbitrage d'hébergement de #770) ;
* installation : `deploy/install-evidence-store-nuc.sh` (idempotent).

## 4. Surface HTTP v1

Base : `/v1`. Transport : HTTP/JSON. En-tête de version :
`X-Evidence-Contract-Version` en réponse, `Accept-Version` en requête.

| méthode | chemin | rôle |
|---|---|---|
| `GET` | `/v1/health` | vivacité et épinglage canonique |
| `GET` | `/v1/contract` | contrat v1 auto-descriptif |
| `GET` | `/v1/checkpoints/{mission_id}/{step_id}` | **checkpoint courant, en un appel** |
| `POST` | `/v1/checkpoints/{mission_id}/{step_id}` | publier une révision immuable |
| `GET` | `/v1/checkpoints/{mission_id}/{step_id}/revisions` | toutes les révisions |
| `GET` | `/v1/revisions/{revision_id}` | une révision par identifiant durable |
| `GET` | `/v1/evidence/{evidence_id}` | une preuve par identifiant durable |

`tenant` et `environment` sont des paramètres de requête obligatoires sur
chaque lecture et chaque écriture : l'isolation est celle du store
canonique, par construction.

## 5. Publication atomique, idempotente, non destructive

`POST /v1/checkpoints/{mission_id}/{step_id}` porte un corps contenant :

```json
{
  "tenant": "tvnv/axon-execution-mcp",
  "environment": "DEV",
  "expected_revision": 0,
  "idempotency_key": "publish-<clé stable>",
  "state": "REVIEWER_READY",
  "role": "REVIEWER",
  "session_id": "ses_...",
  "sha": "ba1cf9e8...",
  "next_action": "resume_reviewer",
  "budget_remaining_seconds": 25506.67065,
  "evidence_refs": [{"id": "..."}],
  "lot": "wqb-...",
  "attempt": 1,
  "native_ref": "https://github.com/tvnv/axon-execution-mcp/pull/819",
  "publisher": "opencode"
}
```

Garanties :

* **révision immuable** — une publication *ajoute* une révision ; aucune
  révision n'est jamais réécrite ;
* **avance atomique du pointeur courant** — la tête est relue *dans* la
  transaction d'écriture (`BEGIN IMMEDIATE`), la révision attendue est
  comparée, puis l'enregistrement canonique est ajouté. La tête ne peut pas
  bouger entre la comparaison et l'écriture ;
* **idempotence** — la même requête avec la même clé d'idempotence rend le
  même résultat et ne crée pas de seconde révision ; la même clé avec une
  requête différente est refusée (`idempotency_conflict`). La correspondance
  est relue **dans** la transaction : le rejeu idempotent tient donc entre
  deux processus distincts (service NUC et CLI), pas seulement au sein
  d'un processus ;
* **écriture obsolète refusée** — un `expected_revision` qui n'est pas la
  révision courante est refusé (`revision_conflict`) et **n'écrit rien** : une
  écriture tardive ne peut jamais écraser la révision courante.

`tenant` et `environment` sont des identifiants structurants : ils sont
parties de la clé d'enregistrement, de la clé de claim et de toute
recherche. La règle R3 du canonique s'y applique donc **aussi** — un
périmètre de forme secrète est refusé **avant** toute persistance.

## 6. Erreurs — sémantique stabilisée

| code | statut | sens |
|---|---|---|
| `invalid_request` | 400 | le corps ne satisfait pas le contrat v1 (y compris un périmètre invalide ou un identifiant de forme secrète) |
| `unauthorized` | 401 | identifiants absents ou invalides |
| `forbidden` | 403 | périmètre non autorisé |
| `not_found` | 404 | checkpoint, révision ou preuve absent(e) |
| `revision_conflict` | 409 | la révision attendue n'est pas la courante |
| `idempotency_conflict` | 409 | clé d'idempotence réutilisée avec une autre requête |
| `unavailable` | 503 | le store est verrouillé ou indisponible |
| `internal` | 500 | échec inattendu |

Le corps d'erreur est toujours `{"api_version": ..., "error": {"code",
"message", "details"}}`. Aucun message ne porte de secret.

Le statut HTTP n'est **jamais écrit en dur** dans la surface : il est lu
dans la table `ERROR_STATUS` du contrat, si bien que la surface HTTP ne
peut pas diverger du contrat. Toute exception est mappée sur un code
stable : une erreur du contrat canonique est une faute du client (`400`),
un store verrouillé est une indisponibilité (`503`).

## 7. Compatibilité v1

* le contrat est versionné (`API_VERSION = "1.0"`) et served par
  `GET /v1/contract` ;
* une évolution **additive** (champ optionnel nouveau, endpoint nouveau)
  conserve tous les champs v1.0 : un client v1.0 antérieur continue de
  fonctionner. Le client fourni (`evidence_store.client`) est écrit comme
  un client *legacy* : il ne lit que les champs déclarés par
  `CHECKPOINT_REQUIRED_FIELDS` et ignore le reste ;
* une version non supportée est **refusée**, jamais coercée ;
* supprimer ou changer le type d'un champ v1.0 est un changement majeur et
  exige une nouvelle version majeure.

## 8. Restitution CLI

GitHub reste le canal de restitution de la CLI : chaque commande imprime un
objet JSON unique, et le RESULT terminal est publié par l'agent sur l'issue
GitHub, en référençant le checkpoint.

```bash
python -m evidence_store publish --tenant tvnv/axon-execution-mcp --environment DEV \
  --mission-id monitor-autonomy-20261130 --step-id REVIEWER \
  --expected-revision 0 --idempotency-key publish-1 \
  --state REVIEWER_READY --role REVIEWER --sha ba1cf9e8... \
  --next-action resume_reviewer --native-ref https://github.com/.../pull/819

python -m evidence_store current --tenant tvnv/axon-execution-mcp --environment DEV \
  --mission-id monitor-autonomy-20261130 --step-id REVIEWER
```

## 9. Tests et qualification

```bash
# Le canonique doit être matérialisé et épinglé AVANT la suite :
# sans cela la suite ÉCHOUE (elle ne saute jamais les tests).
./scripts/fetch-canonical.sh
export AXON_CANONICAL_ROOT="$PWD/vendor/axon-execution-mcp"

python3 -m pytest tests/ -q          # 61 tests ciblés, hermétiques
./scripts/qualify-genbutsu.sh        # qualification isolée du cas #770 / #819
```

| fichier de test | ce qu'il verrouille |
|---|---|
| `test_evidence_store_v1.py` | contrat v1, relecture en un appel, immuabilité, CAS, idempotence, identifiants durables, compatibilité v1 |
| `test_evidence_store_cross_process.py` | CAS et idempotence vérifiés par de **vrais processus** sur une base partagée (un test par thread ne le verrait pas : le verrou du store sérialise les threads d'un même processus) |
| `test_evidence_store_availability.py` | indépendance d'Axon et du Gateway, absence de dépendance tierce, survie au redémarrage de l'API |
| `test_evidence_store_review_regressions.py` | garde-fous des défauts corrigés à la revue : R3 sur `tenant`, sémantique d'erreur, verrouillage du pin, échec (et non saut) de la suite, ledger canonique, robustesse de l'installateur et du démarrage |

La qualification est **isolée** : base propre sous un répertoire temporaire,
port éphémère propre, aucun des services actifs n'est arrêté ni modifié.

## 10. Limites assumées

* **Écriture par le primitif d'append canonique.** L'API n'utilise pas
  `EvidenceStore.ingest()` — l'ingestion par lot ne peut pas exprimer la
  comparaison de la révision attendue exigée par #45 — mais le primitif
  d'append canonique `_insert_record`, **dans la transaction de l'API**. La
  publication est donc rejouée dans le **ledger d'ingestion canonique**
  (`ingest_run`), dans la *même* transaction : un consommateur du store
  canonique voit les publications de l'API dans sa propre piste d'audit, et
  jamais une ligne sans son entrée de ledger. Ce qui n'est pas repris : le
  curseur d'ingestion canonique (`ingest_cursor`), qui sert aux balayages
  incrémentaux des connecteurs — l'API n'est pas un connecteur.
* **L'API v1 n'expose pas d'authentification au niveau du transport** : elle
  n'écoute que sur le loopback et le périmètre est porté par
  `tenant`/`environment`. Une exposition hors NUC exigerait une décision
  d'hébergement distincte.
* **Le canonique est réutilisé par épinglage d'empreinte** : une évolution du
  store canonique impose de ré-épingler, pas de modifier l'API en place.
  L'épinglage est vérifié à l'exécution : un canonique importé d'une autre
  origine, ou modifié après la vérification, est **refusé** — l'API ne
  peut pas annoncer un épinglage qu'elle n'honore pas.
* **Le critère Genbutsu « pendant l'arrêt d'Axon puis du Gateway » n'est pas
  exécuté littéralement** : le mandat interdit d'interrompre les services
  actifs. L'indépendance est établie *structurellement* (aucune importation
  Axon ou Gateway, aucune dépendance tierce, aucune référence à un endpoint
  Axon ou Gateway, unité systemd sans dépendance) et non par arrêt. Le
  critère reste formellement ouvert pour une qualification qui autorise
  l'arrêt.
