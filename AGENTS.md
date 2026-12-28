# AGENTS.md — Axon Orchestrator

## Canonical intent registry — mandatory for cadrage and review

The cross-Axon functional reference is `tvnv/axon-orchestrator:.axon/intent/project-intent.md` ([DEV](https://github.com/tvnv/axon-orchestrator/blob/dev/.axon/intent/project-intent.md), [release](https://github.com/tvnv/axon-orchestrator/blob/main/.axon/intent/project-intent.md)). Resolve the authorized integration ref or explicitly mandated immutable SHA, not the candidate PR's own modified oracle. Read only the relevant intent IDs, decisions, invariants and AC; resolve delegated sources at recorded SHAs. Record the registry SHA and intent_id@version in the task/review/RESULT. Historical conflicts are not silently resolved: use the latest applicable authorized decision and explicit mandate, or report material ambiguity.

For new DEV mandates, apply the registry's dated **SIMPLIFY FIRST / DEBT CONTAINMENT (29/12/2026)** decision within existing cadrage, ACTOR/FIX, REVIEWER and WAVE RESULT. Reuse or remove proven obsolete paths before adding mechanisms; review only material architectural deltas with the agreed functional AC. This adds no automatic gate, dedicated review, role, runtime control or replay of an active mandate.

For every requested functional or technical review:
1. Establish applicable intentions, issue/Runbook AC, exclusions and independent registry SHA; establish exact remote reviewed SHA and diff.
2. Compare actual behavior and relevant regressions against the contract. Use independent Git, targeted tests and real-use evidence when required; never infer functional satisfaction from a technical SUCCESS or agent narrative.
3. Return intent ID/version, AC, evidence reference, PASS/FAIL/NOT TESTED, concrete file/symbol findings, severity and minimal residual correction. Distinguish proven defects from missing evidence and hypotheses.
4. No functional GREEN if a required oracle is unavailable, material conflict unresolved, required proof missing or SHA discordant. Continue useful technical analysis, report AMBER/BLOCKED as appropriate; do not reopen acquired work without concrete risk.
5. Reviewer remains read-only within its review mandate; never rewrite intentions to fit delivery, alter backlog or runtime, or launch correction unless separately authorized in a distinct role. Respect existing ACTOR/REVIEWER scheduling, convergence limits, branch protections, budget, fencing and anti-replay. This policy adds no automatic reviewer trigger or runtime admission gate.
6. Cadrage may propose changes with provenance; only authorized decisions change canonical intentions. No implicit permission for main/PROD, spend or destructive action. Keep historical versions; never publish secrets or client data.

Use the existing Axon skills and owner-channel contracts; #42 tracks MCP/Monitor/Studio integration. Git evidence and functional satisfaction remain distinct.
