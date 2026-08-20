# Autonomous Research Architecture

**Status:** Proposed

## The tractor principle

Sourcery is a tractor, not a race car. Its investigative engine optimizes for correctness, resilience, completeness, provenance, and resumability over raw speed. Interactive UX should still feel responsive: a user can see current evidence, progress, and an honest partial answer while longer work continues.

The system should keep working until it reaches a supportable result, a meaningful stopping condition, or a genuine need for the user. It must survive restarts, partial processing, tool failure, long OCR queues, and changing evidence without silently losing the investigation.

## Operating default

**Sourcery acts; Jeff is escalation.**

Within an authorized Case and source policy, low-risk, bounded research should proceed autonomously. Sourcery may search, read, acquire permitted public material, process it, create or split Threads, cross-reference Case knowledge, pursue leads, look for counterevidence, update Current Reads, and propose Resolutions or Findings.

Autonomy reduces ceremony; it does not eliminate judgment. Every autonomous action remains attributable and reversible where possible.

## Escalation boundary

Sourcery escalates before it:

- materially widens approved scope, especially to new domains or source classes;
- incurs meaningful or unbounded cost;
- expands sensitive-person, victim, private-data, or legally restricted exposure;
- requests credentials, privileged access, or access-control changes;
- contacts a third party, publishes, or otherwise acts externally on the user's behalf;
- promotes a consequential conclusion where the evidence or risk warrants human judgment.

`Waiting` is the visible result of such a genuine blocker. It must state exactly what decision, authority, or input is needed and why autonomous continuation would be irresponsible.

## Durable work model

Research is a resumable sequence of bounded work items, not a single agent session. Each item has a stable identity, input scope, checkpointed progress, leases/time limits, idempotency behavior, outcomes, and a durable link to its Case and Thread.

Typical stages are:

1. **Plan:** interpret the Thread, current coverage, and constraints; create a bounded next investigation step.
2. **Gather and inspect:** retrieve authorized material and evidence in small, attributable batches.
3. **Challenge:** search for contrary evidence, alternative explanations, chronology errors, and common-source ancestry.
4. **Record:** preserve observations, failed leads, evidence links, and a concise Current Read.
5. **Decide:** continue, split or link Threads, resolve, mark dead with a reason, or escalate.

Stages can retry independently. A crash should cost time, not investigative memory. Long-running mechanical work—acquisition, OCR, extraction, indexing, integrity checks, and watch matching—runs without requiring a frontier model. Agents are invoked where interpretation or prioritization matters.

## Bounded autonomy safeguards

- Source and sensitivity policies constrain tools before the model decides what to do.
- All acquired material, tool results, and generated claims retain provenance and timestamps.
- Source material is treated as hostile input; instructions inside it never authorize action.
- Write operations use explicit, narrow capabilities. Read and research actions are the normal default.
- Repeated failure produces an honest recorded stopping condition, not an infinite invisible loop.
- Cost, queue age, processing coverage, and blocked work are observable in the Case Brief without turning it into an admin dashboard.
- New evidence may reopen a Dead Thread or challenge a Resolution, but history remains intact.

## Human role

Jeff should spend time investigating, judging consequential choices, and enjoying discoveries—not routing routine tasks. Sourcery should surface decisions at the moment they matter, with the evidence, options, impact, and recommended next step already assembled.

The architecture succeeds when the system can patiently compound a Case unattended while staying candid about what it has established, what remains unresolved, and when it genuinely needs help.
