# ADR-0001: Additive Investigation Spine

**Status:** Accepted

**Date:** 2026-08-20

## Context

Sourcery already has an authoritative `cases` table, a proven PostgreSQL evidence kernel, and legacy edge-scoped records named `ThreadPull` and `ThreadWatch`. Foundation F0 defines a different first-class Thread: a durable line of inquiry with its own condition, Current Read history, and Resolutions. M1 must add that product spine without reinterpreting historical records or delaying the first usable v2 Case for generalized Claims, Artifacts, Research Runs, or execution infrastructure.

Current Case creation requires `name`, `purpose`, `research_questions`, and `source_policy` at the Repository and Librarian boundaries even though v2 Case creation requires only a Title. The existing non-null Case columns and slug-based idempotency are already used by manifests, feeds, Scout materialization, tests, and deployed data.

## Decision

1. The existing `cases` row remains the authoritative Case identity. M1 does not introduce a replacement Case table, rename `cases.name`, or change existing Case IDs or slugs.
2. `cases.name` remains the stored value. V2 HTTP and human surfaces call it **Title** and map `title` to and from `cases.name`. Existing Repository and MCP callers continue to use `name`.
3. Title-only creation stores the existing non-null defaults: `purpose = ''`, `research_questions = []`, and `source_policy = {}`. A later explicit full creation call for the same exact Case name may fill only fields still holding those defaults. It never overwrites or merges non-empty metadata. This lets an existing validated manifest or feed configure a previously created shell without changing Case identity or silently widening an established policy.
4. Existing `cases.research_questions` remain legacy optional metadata. M1 does not automatically convert, copy, or infer them into Threads.
5. M1 adds first-class `threads` and their supporting Section, relation, state-history, Current Read, reference, and Resolution records. These records are categorically distinct from `thread_pulls`, `thread_watches`, and `thread_watch_runs`. Legacy names, rows, APIs, and receipts keep their current meanings.
6. Corkboard edges remain workbench relationships. They are not Threads and are not converted into Threads.
7. Thread condition is limited to `active`, `waiting`, `resolved`, and `dead`. It is independent of Job, Pull, Watch, OCR, feed, or other execution state. A Job transition cannot directly change Thread condition.
8. Every Thread begins `active` with an initial append-only state-change row. Waiting requires a specific user input or decision, why it matters, and the consequence of declining. Dead requires a concise reason. `resolved` can be entered only by accepting a Resolution in the same database transaction.
9. Current Reads are immutable, monotonically numbered revisions. Corrections append a new revision with a change reason; no M1 service or API updates or deletes a prior revision.
10. M1 Resolutions are accepted at creation and may be created only through the direct human HTTP path. The accepted actor is attribution, not authenticated identity. Librarian/MCP may read Resolutions but does not receive a Resolution-acceptance tool in M1.
11. Accepting a first Resolution atomically creates the Resolution, appends the `resolved` state change, and updates the Thread's current-state projection. Reopening appends an `active` state change and leaves the prior Resolution immutable. A later Resolution must use a newer Current Read, explicitly reference the immediately preceding Resolution, and record why it supersedes it.
12. PostgreSQL is authoritative for the M1 investigation spine and its structured history. The Case Brief is a rebuildable query projection, not another store. No filesystem, graph, vector, event-store, or distributed-state dependency is added.

## Alternatives Considered

- Replace `cases` with a new v2 Case table or rename `cases.name` to `title`. Rejected because it would duplicate identity and impose avoidable compatibility migration.
- Make the legacy research-question array the Thread store or backfill each string into a Thread. Rejected because the strings lack identity, state, authorship, history, and defensible creation time.
- Reuse `ThreadPull`, `ThreadWatch`, or Corkboard edges as first-class Threads. Rejected because each is a narrower historical receipt with different ownership and semantics.
- Derive Thread state from Jobs or store one combined workflow status. Rejected because execution availability does not say who can productively advance an inquiry.
- Keep one mutable Current Read or overwrite a Resolution when a Thread changes. Rejected because it would erase the investigation's prior assessment and accepted stopping basis.
- Store the spine in Case JSON or one generic event table. Rejected because typed relational constraints and ordinary queries provide clearer integrity with less machinery.

## Consequences

- A Case can acquire v2 behavior incrementally without touching its evidence, Findings, Corkboards, Jobs, Watches, or legacy questions.
- M1 adds several small relational tables and transaction rules, but no new infrastructure.
- Service code must lock a Thread while assigning revision/change numbers and must validate same-Case ownership and hierarchy cycles.
- Title-only Cases authorize no source host until an explicit policy-bearing workflow fills the empty default or a later policy-edit capability is approved.
- M1's accepted actor strings are audit attribution only. Authenticated authority and generalized proposal/decision records remain required before autonomous consequential acceptance.

## Compatibility Impact

- Existing table and identifier meanings are unchanged.
- Existing full-argument Repository, CLI, feed, Scout, and MCP calls remain valid.
- Existing MCP `create_case` keeps its name and parameter names; making its non-name parameters optional is a compatible relaxation.
- No migration backfills `research_questions`, Corkboard edges, Pulls, Watches, Jobs, or Findings into the new spine.
- A pre-M1 application can be rolled back over an upgraded database because it ignores the additive tables.
