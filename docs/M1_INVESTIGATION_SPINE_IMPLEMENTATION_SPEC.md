# M1 Investigation Spine Implementation Specification

**Status:** Accepted implementation contract for M1

**Date:** 2026-08-20

**Branch basis:** `reboot/investigative-system` at `01177ff666abcf96508b36a02777115634bab70b`

## Purpose

This document turns M1 of `docs/ROADMAP.md` into an implementation-ready vertical slice. It is intentionally implementation-adjacent: exact tables, constraints, transactions, APIs, module ownership, migrations, compatibility tests, and the end-to-end acceptance fixture are fixed here, but no Sourcery code is implemented by this document.

The controlling decisions are:

- [ADR-0001: Additive Investigation Spine](adr/ADR-0001-additive-investigation-spine.md)
- [ADR-0002: Structured Finding Lineage Beside Canonical Markdown](adr/ADR-0002-structured-finding-lineage.md)

Canonical Foundation F0 documents control product meaning. The ADRs control the bounded M1 architecture. The current implementation and tests control existing behavior that this specification must preserve.

## Outcome

M1 is one additive PostgreSQL-backed slice:

```text
existing Case
  -> optional Section
  -> first-class Thread
       -> append-only state changes
       -> immutable Current Read revisions
            -> exact existing Page or Finding references
       -> accepted Resolution revisions
  -> existing Finding
       -> structured Thread / Resolution contributions
```

The slice must let the existing Federal Register Case open as a v2 Case, show a useful Brief, follow and resolve one real Thread, and reach the same exact Pages and Finding without changing any existing evidence or durable-work identity.

## Scope and explicit exclusions

M1 includes only:

- compatible title-only Case creation;
- Sections;
- first-class Threads;
- typed cross-Thread relations;
- Thread condition history;
- immutable Current Read revisions;
- a narrow Page/Finding reference bridge;
- accepted human Resolutions with reopening and supersession;
- structured Finding contribution lineage;
- a minimal Case Brief projection;
- server-rendered Case and Thread surfaces;
- additive HTTP and Librarian/MCP contracts; and
- migration and compatibility proof.

M1 does not introduce:

- Artifact, Artifact Version, or Representation tables;
- generalized Anchors;
- Claims or Claim revisions;
- Evidence Relationships;
- Coverage Snapshots;
- Research Runs;
- generalized Authority Decisions;
- generalized Tool Invocation;
- vector or semantic retrieval;
- graph database infrastructure;
- distributed workers or compute governance;
- a frontend framework rewrite;
- agent swarms;
- automatic entity resolution; or
- any automatic semantic backfill of legacy data.

The existing `Document` / `Page` path is the only M1 exact-evidence specialization. The existing `Finding` is the only M1 durable synthesis specialization.

## Current implementation facts that constrain M1

1. `cases.name` is `VARCHAR(300) NOT NULL` and is returned as `name` by `Repository` and Librarian. Case creation is idempotent by the slug derived from `name`.
2. `cases.purpose`, `research_questions`, and `source_policy` are non-null. Current callers always pass them.
3. `cli.py` and `feeds.py` pass full Case dictionaries to `Repository.create_case`. `scout.py` materializes a fully validated `Case` directly.
4. Intake obtains its approved hosts from the stored `source_policy`. A title-only Case with `{}` authorizes no acquisition.
5. `ThreadPull` and `ThreadWatch` belong to Corkboard edges. Their statuses and result receipts are operational/research-action history, not first-class inquiry state.
6. `Repository` owns existing Case/evidence/search projections. `CorkboardService` and `CaseCompoundsService` own transactional domain behavior around their own tables.
7. `FindingService` writes canonical Markdown first and then inserts the `findings` cache row. Accepted rechecks compare the cached timestamp and content hash against the file, update both, and restore the file if the database operation fails.
8. FastAPI currently has no Case-create or Case-detail HTTP routes and no authentication identity. Reviewer/author strings are attribution only.
9. M1 Resolution acceptance is an intentionally UI/HTTP-only workflow operation, not an authenticated human-authority or authorization boundary. The absence of an MCP acceptance tool limits the M1 transport surface; it is not a security control. Authenticated identity and Authority Decisions remain deferred.
10. Tests normally create the current schema with `Base.metadata`. `tests/test_ocr_schema.py` separately proves the Alembic chain and currently expects `0010_collection_scout` at head.
11. PostgreSQL, one web process, one worker process, and the existing filesystem roots are sufficient for M1.

## Exact database shape

M1 adds eight tables in one migration. It changes no existing column or row. IDs continue to use `new_id(prefix)` and fit the existing `VARCHAR(64)` convention. All timestamps are UTC `TIMESTAMPTZ` values supplied by the application. Text-length limits listed in the API section are also enforced in the service because PostgreSQL `TEXT` does not carry them.

### `case_sections`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `section_<uuid>`. |
| `case_id` | `VARCHAR(64)` | no | Existing Case owner. |
| `title` | `VARCHAR(300)` | no | Human-only organizational label. |
| `display_order` | `INTEGER` | no | Non-negative ordering hint; default `0`. Ties are valid. |
| `created_at` | `TIMESTAMPTZ` | no | Creation receipt. |
| `updated_at` | `TIMESTAMPTZ` | no | Latest title/order change. |

Constraints and indexes:

- primary key on `id`;
- foreign key `case_id -> cases.id ON DELETE CASCADE`;
- unique `(case_id, id)` to support same-Case composite references;
- `CHECK (btrim(title) <> '')`;
- `CHECK (display_order >= 0)`; and
- index `(case_id, display_order, created_at, id)`.

Section titles are not unique. Two similarly named organizational headings do not become an identity or epistemic conflict.

### `threads`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `thread_<uuid>`. |
| `case_id` | `VARCHAR(64)` | no | Case and shared-memory boundary. |
| `section_id` | `VARCHAR(64)` | yes | Optional human organization. |
| `parent_thread_id` | `VARCHAR(64)` | yes | Optional decomposition/organization parent. |
| `inquiry` | `TEXT` | no | Original natural-language inquiry; immutable through M1 services. |
| `title` | `VARCHAR(300)` | yes | Optional concise display title. |
| `state` | `VARCHAR(40)` | no | Current projection: `active`, `waiting`, `resolved`, or `dead`. |
| `display_order` | `INTEGER` | no | Non-negative sibling ordering hint; default `0`. |
| `created_at` | `TIMESTAMPTZ` | no | Creation receipt. |
| `updated_at` | `TIMESTAMPTZ` | no | Latest explicit Thread mutation. |

Constraints and indexes:

- primary key on `id`;
- foreign key `case_id -> cases.id ON DELETE CASCADE`;
- unique `(case_id, id)`;
- same-Case composite foreign key `(case_id, section_id) -> case_sections(case_id, id)`;
- same-Case self foreign key `(case_id, parent_thread_id) -> threads(case_id, id)`;
- the two composite foreign keys are `DEFERRABLE INITIALLY DEFERRED` and use `NO ACTION`; Section deletion first unassigns its Threads in the same transaction;
- `CHECK (parent_thread_id IS NULL OR parent_thread_id <> id)`;
- `CHECK (btrim(inquiry) <> '')`;
- `CHECK (title IS NULL OR btrim(title) <> '')`;
- `CHECK (state IN ('active', 'waiting', 'resolved', 'dead'))`;
- `CHECK (display_order >= 0)`;
- index `(case_id, state, updated_at DESC, id)`;
- index `(case_id, section_id, display_order, id)`; and
- index `(case_id, parent_thread_id, display_order, id)`.

The service rejects parent cycles. PostgreSQL foreign keys alone do not establish acyclicity.

### `thread_relations`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `threadrel_<uuid>`. |
| `case_id` | `VARCHAR(64)` | no | Same-Case constraint key. |
| `source_thread_id` | `VARCHAR(64)` | no | Directional source. |
| `target_thread_id` | `VARCHAR(64)` | no | Directional target. |
| `relation_type` | `VARCHAR(40)` | no | M1 vocabulary below. |
| `rationale` | `TEXT` | no | Why the cross-link is useful; not proof. |
| `created_by` | `VARCHAR(200)` | no | Attribution string. |
| `created_at` | `TIMESTAMPTZ` | no | Creation receipt. |
| `retired_at` | `TIMESTAMPTZ` | yes | One-way retirement time. |
| `retired_by` | `VARCHAR(200)` | yes | Retirement attribution. |
| `retirement_reason` | `TEXT` | yes | Why the navigational relation is no longer used. |

Constraints and indexes:

- primary key on `id`;
- foreign key `case_id -> cases.id ON DELETE CASCADE`;
- same-Case composite foreign keys from `(case_id, source_thread_id)` and `(case_id, target_thread_id)` to `threads(case_id, id)`;
- `CHECK (source_thread_id <> target_thread_id)`;
- `CHECK (relation_type IN ('depends_on', 'contradicts', 'shares_evidence', 'continuation_of', 'contributes_to'))`;
- non-blank checks for `rationale` and `created_by`;
- all-or-none check for `retired_at`, `retired_by`, and `retirement_reason`, with a non-blank reason when retired;
- partial unique index on `(source_thread_id, target_thread_id, relation_type) WHERE retired_at IS NULL`;
- indexes on `source_thread_id` and `target_thread_id`.

Relations are directional records even when a label such as `shares_evidence` reads symmetrically. The UI reads both incoming and outgoing relations and does not infer proof, causation, or Claim semantics.

### `thread_current_reads`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `currentread_<uuid>`. |
| `thread_id` | `VARCHAR(64)` | no | Owning Thread. |
| `revision_number` | `INTEGER` | no | Monotonic per Thread, beginning at `1`. |
| `assessment` | `TEXT` | no | Best present answer or framing. |
| `uncertainty_summary` | `TEXT` | no | Material contradiction/limitation; may be empty. |
| `next_move` | `TEXT` | no | Most useful next move; may be empty when none is useful. |
| `change_reason` | `TEXT` | no | Why this revision replaced the previous read. |
| `authoring_actor` | `VARCHAR(200)` | no | Human/process/agent attribution. |
| `authoring_model` | `VARCHAR(200)` | yes | Optional model identity. |
| `created_at` | `TIMESTAMPTZ` | no | Revision creation time. |

Constraints and indexes:

- primary key on `id`;
- foreign key `thread_id -> threads.id ON DELETE CASCADE`;
- unique `(thread_id, id)`;
- unique `(thread_id, revision_number)`;
- `CHECK (revision_number >= 1)`;
- non-blank checks for `assessment`, `change_reason`, and `authoring_actor`; and
- index `(thread_id, revision_number DESC)`.

There is no `updated_at`. No M1 code path issues `UPDATE` or `DELETE` for a Current Read. A correction locks the Thread and inserts the next revision.

### `thread_current_read_refs`

This is deliberately not named or modeled as an Anchor or Evidence Relationship.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `currentreadref_<uuid>`. |
| `current_read_id` | `VARCHAR(64)` | no | Immutable Current Read revision. |
| `page_id` | `VARCHAR(64)` | yes | Exact existing PDF Page target. |
| `finding_id` | `VARCHAR(64)` | yes | Existing Finding identity target. |
| `finding_content_sha256` | `VARCHAR(64)` | yes | Cache-content hash observed when a Finding was referenced. |
| `finding_updated_at` | `TIMESTAMPTZ` | yes | Cache revision timestamp observed at reference creation. |
| `note` | `TEXT` | no | Why the target matters to this read; no evidence role. |
| `display_order` | `INTEGER` | no | Non-negative order within the read; default `0`. |
| `created_at` | `TIMESTAMPTZ` | no | Creation receipt. |

Constraints and indexes:

- primary key on `id`;
- foreign key `current_read_id -> thread_current_reads.id ON DELETE CASCADE`;
- foreign keys to existing `pages.id` and `findings.id` with default `NO ACTION` behavior;
- exactly-one-target check:
  - Page target requires `page_id` and requires all Finding fields to be null; or
  - Finding target requires `finding_id`, a 64-character observed hash, and `finding_updated_at`, with `page_id` null;
- `CHECK (display_order >= 0)`;
- non-blank `note`;
- unique `(current_read_id, page_id)` where `page_id IS NOT NULL`;
- unique `(current_read_id, finding_id)` where `finding_id IS NOT NULL`; and
- index `(current_read_id, display_order, id)`.

The service joins `Page -> Document` or reads `Finding.case_id` and rejects cross-Case references before insertion. This cannot be expressed as a simple foreign key without changing existing Page/Finding keys, so it is a transactional service invariant with direct tests.

The Finding hash/timestamp is a drift detector, not a generalized Finding version. Reads report `target_changed: true` if the current cache no longer matches. M1 does not reconstruct prior Finding content. Existing Page identity remains the exact PDF citation specialization and continues to resolve through Lightbox.

### `resolutions`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `resolution_<uuid>`. |
| `thread_id` | `VARCHAR(64)` | no | Resolved Thread. |
| `revision_number` | `INTEGER` | no | Monotonic accepted Resolution number for the Thread. |
| `basis_current_read_id` | `VARCHAR(64)` | no | Exact Current Read accepted as immediate basis. |
| `statement` | `TEXT` | no | Bounded answer. |
| `remaining_uncertainty` | `TEXT` | no | What remains uncertain; may be empty. |
| `stop_reason` | `TEXT` | no | Why further work stopped. |
| `supersedes_resolution_id` | `VARCHAR(64)` | yes | Immediately previous accepted Resolution. |
| `supersession_reason` | `TEXT` | yes | Why the later Resolution replaces the prior one. |
| `accepted_by` | `VARCHAR(200)` | no | Direct human attribution in M1. |
| `accepted_at` | `TIMESTAMPTZ` | no | Acceptance time. |
| `created_at` | `TIMESTAMPTZ` | no | Row creation time; equal to acceptance time in M1. |

Constraints and indexes:

- primary key on `id`;
- foreign key `thread_id -> threads.id ON DELETE CASCADE`;
- unique `(thread_id, id)`;
- unique `(thread_id, revision_number)`;
- same-Thread composite foreign key `(thread_id, basis_current_read_id) -> thread_current_reads(thread_id, id)`;
- same-Thread self foreign key `(thread_id, supersedes_resolution_id) -> resolutions(thread_id, id)`;
- `CHECK (revision_number >= 1)`;
- first-revision/supersession check:
  - revision `1` has no superseded Resolution or supersession reason; and
  - revision `> 1` has both, with a non-blank reason;
- non-blank checks for `statement`, `stop_reason`, and `accepted_by`; and
- index `(thread_id, revision_number DESC)`.

The service additionally requires a later Resolution to point to the immediately preceding Resolution and to use a Current Read revision newer than that prior Resolution's basis.

### `thread_state_changes`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `threadstate_<uuid>`. |
| `thread_id` | `VARCHAR(64)` | no | Owning Thread. |
| `change_number` | `INTEGER` | no | Monotonic per Thread, beginning at `1`. |
| `prior_state` | `VARCHAR(40)` | yes | Null only for initial creation. |
| `new_state` | `VARCHAR(40)` | no | New Thread condition. |
| `reason` | `TEXT` | no | Transition reason; also the Waiting “why” or Dead reason. |
| `actor` | `VARCHAR(200)` | no | Human/process attribution. |
| `requested_input` | `TEXT` | yes | Exact input/decision needed in Waiting. |
| `decline_consequence` | `TEXT` | yes | What happens if the user declines. |
| `recommendation` | `TEXT` | yes | Recommended choice when available. |
| `resolution_id` | `VARCHAR(64)` | yes | Accepted Resolution for a `resolved` transition. |
| `created_at` | `TIMESTAMPTZ` | no | Transition time. |

Constraints and indexes:

- primary key on `id`;
- foreign key `thread_id -> threads.id ON DELETE CASCADE`;
- unique `(thread_id, change_number)`;
- same-Thread composite foreign key `(thread_id, resolution_id) -> resolutions(thread_id, id)`;
- valid-state checks for nullable `prior_state` and required `new_state`;
- `CHECK (change_number >= 1)`;
- `CHECK (prior_state IS NULL OR prior_state <> new_state)`;
- initial row check: change `1` is exactly `NULL -> active`; later rows require a prior state;
- Waiting check: `requested_input` and `decline_consequence` are non-blank only when `new_state = 'waiting'`; `recommendation` is optional only in that state; all three are null otherwise;
- Resolution check: `resolution_id` is required exactly when `new_state = 'resolved'`;
- non-blank `reason` and `actor`; and
- index `(thread_id, change_number DESC)`.

`threads.state` must equal the latest `new_state`. The transaction service, not a trigger, maintains this projection while holding the Thread row lock.

### `finding_contributions`

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | `VARCHAR(64)` | no | Primary key; `findingcontrib_<uuid>`. |
| `finding_id` | `VARCHAR(64)` | no | Existing Finding cache identity. |
| `thread_id` | `VARCHAR(64)` | no | Contributing Thread. |
| `resolution_id` | `VARCHAR(64)` | yes | Optional accepted Resolution from that Thread. |
| `contribution_note` | `TEXT` | no | Concise description of the contribution. |
| `display_order` | `INTEGER` | no | Non-negative order within the Finding; default `0`. |
| `created_by` | `VARCHAR(200)` | no | Attribution string. |
| `created_at` | `TIMESTAMPTZ` | no | Creation receipt. |
| `withdrawn_at` | `TIMESTAMPTZ` | yes | One-way withdrawal time. |
| `withdrawn_by` | `VARCHAR(200)` | yes | Withdrawal attribution. |
| `withdrawal_reason` | `TEXT` | yes | Why the lineage assertion was withdrawn. |

Constraints and indexes:

- primary key on `id`;
- foreign key `finding_id -> findings.id ON DELETE CASCADE`;
- foreign key `thread_id -> threads.id ON DELETE CASCADE`;
- same-Thread composite foreign key `(thread_id, resolution_id) -> resolutions(thread_id, id)`;
- `CHECK (display_order >= 0)`;
- non-blank checks for `contribution_note` and `created_by`;
- all-or-none check for withdrawal fields, with a non-blank reason;
- partial unique index `(finding_id, thread_id) WHERE resolution_id IS NULL AND withdrawn_at IS NULL`;
- partial unique index `(finding_id, thread_id, resolution_id) WHERE resolution_id IS NOT NULL AND withdrawn_at IS NULL`;
- index `(finding_id, display_order, created_at, id)`; and
- index `thread_id`.

The service validates `Finding.case_id == Thread.case_id`. When supplied, the composite foreign key and service both validate that the Resolution belongs to that Thread. Withdrawn rows remain visible in full lineage history but are excluded from the Brief and default active contribution list.

## Transactional behavior

### Compatible Case creation

`cases` receives no migration.

`Repository.create_case` becomes:

```python
create_case(
    *,
    name,
    purpose="",
    research_questions=None,
    source_policy=None,
)
```

`None` becomes a fresh `[]` or `{}` before persistence. Existing positional behavior does not change because the method remains keyword-only.

When the slug does not exist, the Repository creates the current Case row exactly as it does now. When the slug exists:

1. it returns the same Case identity;
2. if and only if the stored `name` exactly matches the requested `name`, each stored default-empty field may be filled from a non-empty incoming value;
3. it never overwrites or merges a non-empty stored value;
4. it never creates Threads from either old or incoming `research_questions`; and
5. it performs any fill-only reconciliation while locking the Case row.

This rule lets an explicit validated manifest/feed call add its purpose and approved-host policy to a title-only shell. A title-only request cannot clear an established purpose, questions, or source policy.

The new HTTP path strips and validates Title, rejects a Title that produces an empty slug, and returns `409` when that slug belongs to a differently spelled stored `name`. It also returns `409` when the request supplies a non-empty metadata value that conflicts with an already non-empty stored value; omitted/default fields are not conflicts. The direct legacy Repository behavior remains slug-idempotent for compatibility.

An empty `source_policy` approves no hosts. M1 adds no implicit acquisition permission and no general policy-edit endpoint.

### Sections and hierarchy

- Creating a Thread atomically inserts `threads(state='active')` and state change `1` (`NULL -> active`), attributed to the request actor with the deterministic reason `Thread created`.
- The original `inquiry` cannot be patched. Reframing uses a Current Read, child Thread, or `continuation_of` relation.
- Section assignment and parent assignment must remain in the same Case.
- A Section delete first sets `section_id = NULL` on its Threads, updates their `updated_at`, and then deletes only the Section.
- Parent changes take a Case-scoped PostgreSQL transaction advisory lock, validate the proposed ancestor chain with a recursive query, and reject a cycle with `409`. This avoids concurrent cross-updates creating a cycle.
- Parent/child hierarchy does not change retrieval scope, memory, evidence, or truth.

### Thread relation lifecycle

- Creation is idempotent only for the same active source/target/type and identical rationale/creator. A conflicting duplicate returns `409` rather than silently rewriting the existing relation.
- Retirement locks the row and fills the three retirement fields once. It never deletes the relation.
- The finite M1 vocabulary requires a migration to add a new type. Free-form semantics remain in `rationale`.

### Current Read append

The service:

1. locks the Thread;
2. requires the request's `expected_revision_number` to equal the latest number, using `0` when no Current Read exists;
3. requires the Thread to be `active` or `waiting`; a Resolved or Dead Thread must be reopened first;
4. assigns `revision_number = latest + 1`;
5. validates no more than 50 references;
6. resolves every Page through `Page -> Document` and every Finding through `Finding`;
7. rejects any target outside the Thread Case;
8. snapshots the Finding cache hash/timestamp where applicable;
9. inserts the Current Read and all refs atomically; and
10. updates `threads.updated_at`.

No update/delete operation exists. A failed reference validation leaves no revision or partial refs.

### Thread state transitions

All transitions lock the Thread, compare the caller's `expected_state`, obtain the next `change_number`, insert history, and update `threads.state`/`updated_at` in one transaction.

Allowed M1 paths are:

| Current | Operation | New |
| --- | --- | --- |
| `active` | ordinary transition | `waiting` or `dead` |
| `waiting` | ordinary transition | `active` or `dead` |
| `active` or `waiting` | accept Resolution | `resolved` |
| `resolved` or `dead` | reopen | `active` |

No same-state transition is recorded. `resolved` is unavailable to the ordinary transition endpoint. `dead` and `resolved` can leave only through the explicit reopen operation.

Waiting requires `requested_input`, `reason`, and `decline_consequence`. Recommendation is optional. A queued, leased, retrying, failed, or watching Job cannot invoke this transition as a side effect.

### Resolution acceptance, reopening, and supersession

M1 accepts a Resolution only through the direct human-facing HTTP/UI path. `accepted_by` is an attribution string, not proof of an authenticated identity or an Authority Decision. Keeping this operation off the M1 MCP surface is a deliberately narrow workflow/transport boundary and must not be described or implemented as a security boundary. Authenticated authority remains deferred beyond M1.

For the first Resolution:

- the Thread must be `active` or `waiting`;
- `expected_state` must match;
- `basis_current_read_id` must be the Thread's latest Current Read;
- the basis must contain at least one valid Page or Finding reference in M1;
- no prior Resolution or supersession fields may exist; and
- the Resolution, resolved state-change row, and current-state update commit atomically.

Reopening:

- requires a non-blank reason and actor;
- appends `resolved/dead -> active`;
- does not alter a prior Resolution, Finding contribution, or Current Read; and
- does not create a Current Read automatically.

For a later Resolution:

- the Thread must have been reopened and currently be `active` or `waiting`;
- the request must identify the immediately prior Resolution;
- the basis must be a Current Read revision newer than the prior Resolution's basis;
- a non-blank supersession reason is required; and
- the new Resolution points backward; the old row is never updated or deleted.

When a Thread is `resolved`, its current Resolution is the Resolution attached to the latest state change. When reopened, there is no current accepted Resolution for the Thread state, but prior Resolutions remain history.

### Finding contribution lifecycle

- Creating or withdrawing a contribution never calls the Finding Markdown renderer and never modifies `findings`.
- Creation locks/reads the Finding and Thread, validates same-Case ownership, validates the optional Resolution, and inserts only the sidecar.
- An exact repeated creation returns the existing row. A duplicate active identity with different note/order/creator returns `409`.
- Withdrawal is one-way and preserves the original row. A replacement can be added after withdrawal because uniqueness applies only to active rows.
- The full lineage response includes active and withdrawn rows. The default Brief uses active rows only.

## HTTP contract

All new JSON routes live under the existing FastAPI application and `/api` prefix. They use Pydantic models and the existing error style.

Common validation bounds:

- Title/Section/Thread display title: 1–300 characters after whitespace normalization;
- inquiry, assessment, uncertainty, next move, transition reason, Resolution text, contribution note, and relation rationale: at most 4,000 characters; required fields must remain non-blank;
- actor/model values: 1–200 characters when present;
- Current Read references: 0–50;
- Case research questions: 0–50, each at most 2,000 characters;
- list limits: default 50, maximum 200 unless a lower fixed Brief limit is stated; and
- IDs: 1–64 characters.

Unknown resources return `404`. Cross-owner requests and unsupported semantic combinations return `400`. Stale expected state, hierarchy cycles, slug collisions, non-identical idempotency conflicts, and stale Resolution bases return `409`. Pydantic shape/bound failures return `422`.

### Resource projections

`CaseV2`:

```json
{
  "id": "case_...",
  "slug": "federal-register-opening-2025",
  "title": "Federal Register — Opening 2025",
  "purpose": "...",
  "research_questions": ["legacy optional metadata"],
  "source_policy": {"approved_hosts": ["..."]},
  "created_at": "..."
}
```

The v2 HTTP response uses `title`, not `name`. Repository and existing MCP responses retain `name`.

`ThreadSummary` contains:

- `id`, `case_id`, `section_id`, `parent_thread_id`;
- `inquiry`, nullable `title`, `state`, `display_order`;
- nullable latest `current_read`;
- nullable `current_resolution` only while currently Resolved; and
- `created_at` and `updated_at`.

`GET /api/threads/{thread_id}` additionally contains all Current Read revisions (bounded to 50 by default), state history (100), Resolution history (50), child summaries, active and retired incoming/outgoing relations, and active Finding contributions. Every collection is deterministically ordered by its sequence/order then ID.

### Case routes

| Method and path | Request | Success |
| --- | --- | --- |
| `GET /api/cases?limit=50` | Query limit 1–50. | `200 {"cases": [CaseV2]}`. |
| `POST /api/cases` | `title` required; optional `purpose`, `research_questions`, `source_policy`. | `201 {"case": CaseV2}` when created; `200` for the same existing Case; `409` for slug or non-empty metadata conflict. |
| `GET /api/cases/{case_id}` | None. | `200 {"case": CaseV2}`. |
| `GET /api/cases/{case_id}/brief` | None; projection limits are fixed below. | `200 {"brief": CaseBrief}`. |

POST does not update non-empty existing metadata and does not create a Thread from `research_questions`.

### Section routes

| Method and path | Request | Success |
| --- | --- | --- |
| `GET /api/cases/{case_id}/sections` | None. | `200 {"sections": [...]}`. |
| `POST /api/cases/{case_id}/sections` | `title`, optional `display_order=0`. | `201 {"section": ...}`. |
| `PATCH /api/sections/{section_id}` | At least one of `title` or `display_order`. | `200 {"section": ...}`. |
| `DELETE /api/sections/{section_id}` | None. | `204` after unassigning, not deleting, member Threads. |

### Thread and relation routes

| Method and path | Request | Success |
| --- | --- | --- |
| `GET /api/cases/{case_id}/threads` | Optional `state`; `limit` 1–200. | `200 {"threads": [ThreadSummary]}` as a flat deterministic list. |
| `POST /api/cases/{case_id}/threads` | `inquiry`, optional `title`, `section_id`, `parent_thread_id`, `display_order=0`; required `actor`. | `201 {"thread": ThreadSummary, "state_change": ...}`. |
| `GET /api/threads/{thread_id}` | Optional bounded history limits. | `200 {"thread": ThreadDetail}`. |
| `PATCH /api/threads/{thread_id}` | At least one of `title` (nullable to clear), `section_id` (nullable), `parent_thread_id` (nullable), `display_order`. | `200 {"thread": ThreadSummary}`. |
| `POST /api/threads/{thread_id}/relations` | `target_thread_id`, `relation_type`, `rationale`, `actor`. | `201` new or `200` exact repeat: `{"relation": ...}`. |
| `POST /api/thread-relations/{relation_id}/retirements` | `actor` and `reason`. | `201 {"relation": ...}`; exact repeat may return `200`. |

Thread patch never accepts `inquiry` or `state`.

### Current Read routes

| Method and path | Request | Success |
| --- | --- | --- |
| `GET /api/threads/{thread_id}/current-reads?limit=50` | Limit 1–50. | `200 {"current_reads": [...]}` newest first. |
| `POST /api/threads/{thread_id}/current-reads` | `expected_revision_number` (`0` for the first), `assessment`, optional `uncertainty_summary=""` and `next_move=""`, `change_reason`, `authoring_actor`, optional `authoring_model`, and `references`. | `201 {"current_read": ...}`. |

Each reference has exactly one of `page_id` or `finding_id` plus required `note` and optional `display_order`. The response enriches Page refs with existing Page/document/source label/Lightbox metadata and Finding refs with title, legacy status, observed hash/time, and `target_changed`.

### State and Resolution routes

| Method and path | Request | Success |
| --- | --- | --- |
| `POST /api/threads/{thread_id}/state-changes` | `expected_state`, `new_state` (`active`, `waiting`, or `dead`), `reason`, `actor`, plus Waiting fields when required. | `201 {"thread": ThreadSummary, "state_change": ...}`. |
| `POST /api/threads/{thread_id}/resolutions` | `expected_state`, `basis_current_read_id`, `statement`, optional `remaining_uncertainty=""`, `stop_reason`, `accepted_by`, and conditional supersession fields. | `201 {"thread": ..., "resolution": ..., "state_change": ...}`. |
| `POST /api/threads/{thread_id}/reopenings` | `expected_state` (`resolved` or `dead`), `reason`, `actor`. | `201 {"thread": ..., "state_change": ...}`. |

There is no PATCH/DELETE Resolution route and no generic “set state to Resolved” route.

### Finding-lineage routes

| Method and path | Request | Success |
| --- | --- | --- |
| `GET /api/findings/{finding_id}/contributions?include_withdrawn=true` | Boolean defaults true for full lineage inspection. | `200 {"finding": FindingSummary, "contributions": [...]}`. |
| `POST /api/findings/{finding_id}/contributions` | `thread_id`, optional `resolution_id`, `contribution_note`, optional `display_order=0`, `created_by`. | `201` new or `200` exact repeat. |
| `POST /api/findings/{finding_id}/contributions/{contribution_id}/withdrawals` | `actor` and `reason`. | `201` new withdrawal or `200` exact repeat. |

`FindingSummary` uses the current `findings` cache fields, calls `status` `legacy_status` in the new response, includes existing citations/Lightbox URLs, and includes the canonical relative `path`. It does not claim a new authority, epistemic, or publication state.

### Human HTML routes

M1 keeps the existing Jinja/server-rendered approach:

- `GET /cases/new` — title-only creation form;
- `GET /cases/{case_id}` — Case Brief;
- `GET /cases/{case_id}/threads` — deliberate Threads lens;
- `GET /threads/{thread_id}` — Current Read, references, state, relations, Resolution, and progressively disclosed history.

These pages use the same service/API contracts, link Page refs to the unchanged `/lightbox/pages/{page_id}` route, and link existing boards to `/corkboard/{corkboard_id}`. No SPA router, component platform, or design-system rewrite is part of M1.

## Minimal Case Brief projection

The Brief is queried on demand and is never stored in M1.

`CaseBrief` contains exactly:

| Field | Deterministic M1 rule |
| --- | --- |
| `case` | `CaseV2`. |
| `current_picture` | Latest Current Read from up to five non-Dead Threads, ordered by Current Read creation descending then ID. Each item includes Thread state, traceable refs, and current Resolution when applicable. |
| `most_active_threads` | Up to ten `active` Threads ordered by `threads.updated_at DESC`, `display_order`, then ID. “Active” is Thread condition, not a running Job assertion. |
| `needs_you` | Up to ten `waiting` Threads joined to their latest state change, including requested input, why, decline consequence, and recommendation. |
| `important_findings` | Up to ten Findings with at least one active contribution, ordered by `findings.updated_at DESC` then ID. Includes legacy status, current assessment, citations, and contribution summaries. |
| `coverage` | Existing `Repository.get_case_coverage` projection plus the current Librarian absence qualification. |
| `operational_attention` | `null` when no operations service is configured; otherwise only `attention_required`, `attention_reasons`, and `coverage_qualification` from the existing Case Pulse. It never changes Thread state. |

M1 deliberately omits `meaningful_changes` and `worth_pulling`. There is no honest user-relative read ledger or lead/orientation record from which to derive them yet. The HTML page omits those headings rather than filling them with generic activity.

For a new title-only Case, the Brief returns empty investigation collections and zero coverage. It does not fabricate orientation results or Threads.

## Librarian and MCP contract

### Compatibility

- Every existing MCP tool name remains registered.
- Existing tool parameters and meanings remain valid.
- Existing `create_case` keeps `name`, `purpose`, `research_questions`, and `approved_hosts`. The latter three become optional with empty defaults; `name` remains required. Existing full calls are unchanged.
- Existing search, Page, provenance, coverage, Finding, Corkboard, recheck, Job/Pulse, Pull, Watch, feed, and Scout behavior is untouched.
- Existing evidence-return bounds, `content_is_untrusted_evidence`, and absence qualification remain.
- `pull_thread` and `watch_edge` retain their legacy meanings and names. New first-class Thread tools use `thread` without renaming old tools.

### New M1 tools

The MCP server adds:

- `get_case(case_id)`;
- `get_case_brief(case_id)`;
- `list_threads(case_id, state="", limit=50)`;
- `get_thread(thread_id)`;
- `create_thread(case_id, inquiry, actor, title="", section_id="", parent_thread_id="", display_order=0)`;
- `append_thread_current_read(thread_id, expected_revision_number, assessment, change_reason, author, references, uncertainty_summary="", next_move="", authoring_model="")`;
- `create_thread_relation(source_thread_id, target_thread_id, relation_type, rationale, author)`;
- `retire_thread_relation(relation_id, reason, author)`;
- `get_finding_contributions(finding_id, include_withdrawn=True)`;
- `add_finding_contribution(finding_id, thread_id, contribution_note, author, resolution_id="", display_order=0)`; and
- `withdraw_finding_contribution(finding_id, contribution_id, reason, author)`.

Structural writes return ordinary typed envelopes. Reads containing Current Read/Finding assessment or evidence-reference enrichment use the existing untrusted-evidence wrapper and remain bounded.

M1 intentionally does not register MCP tools to:

- accept a Resolution;
- reopen a Resolved/Dead Thread;
- transition a Thread into Waiting or Dead;
- alter canonical Finding Markdown through lineage; or
- turn a Job/Pull/Watch result into Thread state.

This keeps M1 Resolution acceptance on the direct UI/HTTP workflow while generalized authority and authenticated identity remain deferred. It is not an authentication or authorization control: actor strings remain attribution only, and the lack of an MCP tool must not be treated as a security boundary. Existing `create_finding` remains as historical compatibility behavior; M1 does not broaden it.

## Service and module ownership

| Current or proposed area | M1 responsibility |
| --- | --- |
| `src/sourcery/models.py` | Add the eight ORM models and exact constraints/indexes. Do not change existing model meanings. |
| new `src/sourcery/investigations.py` | Own Section/Thread/relation/state/Current Read/Resolution/contribution transactions, same-Case checks, hierarchy-cycle checks, immutable projections, and the database portion of the Brief. |
| `src/sourcery/repository.py` | Keep evidence/search/Finding-cache authority. Relax Case creation arguments, perform fill-only default reconciliation, and expose only small existing-record read helpers the investigation service genuinely needs. Do not turn Repository into the whole domain service. |
| `src/sourcery/findings.py` | No M1 semantic change. Continue canonical Markdown creation, citation validation, atomic replacement, and DB-cache insertion. |
| `src/sourcery/compounds.py` | No M1 semantic change. Recheck hash/timestamp, file rollback, proposal, and decision behavior remain intact. |
| `src/sourcery/corkboard.py`, `edge_review.py`, `corkboard_routes.py` | No Thread/Claim conversion. Existing Page/Entity cards, Pulls, Watches, evidence roles, optimistic versions, and decisions remain. Case HTML links to them. |
| `src/sourcery/thread_watch.py` | No change except imports only if unavoidable. It remains the legacy edge-watch service. |
| new `src/sourcery/investigation_routes.py` | Own Pydantic request models, additive JSON routes, and consistent 400/404/409 mapping. |
| `src/sourcery/web.py` | Add the service/router as optional keyword-only `create_app` dependencies so existing test fakes remain valid; construct them in production and add the minimal HTML Case/Thread routes while retaining Lightbox/Corkboard routes. |
| `src/sourcery/librarian.py` | Accept the new service as a final optional keyword argument without reordering existing constructor parameters, preserve current wrappers, add bounded M1 wrappers, and compose Brief coverage/Pulse qualifiers. |
| `src/sourcery/mcp_server.py` | Construct the service and register only the additive tools listed above. Preserve all current tools. |
| `src/sourcery/jobs.py` and `worker.py` | No Thread-state writes and no schema changes. Case Pulse remains an operational qualifier only. |
| templates/static assets | Add only the Case form, Brief, Threads lens, and Thread detail needed for the server-rendered slice. Reuse existing Lightbox/Corkboard links and visual assets where appropriate. |
| Compose, Docker, Unraid | No M1 topology or dependency change. |

## Mapping from every M1 record to current tables

| M1 record | Existing records it references | Rule |
| --- | --- | --- |
| `case_sections` | `cases` | Organization only; cascade with Case. |
| `threads` | `cases`, optional `case_sections`, optional parent `threads` | Case is authoritative; no legacy question/Pull/Watch source row. |
| `thread_relations` | two `threads` | Same Case; navigational, not evidence. |
| `thread_state_changes` | `threads`, optional `resolutions` | Thread condition only; no `jobs`, `thread_pulls`, or `thread_watches` FK. |
| `thread_current_reads` | `threads` | Immutable assessment history. |
| `thread_current_read_refs` | `thread_current_reads` plus exactly one `pages` or `findings` row | Page remains exact PDF target; Finding remains current legacy identity/cache. |
| `resolutions` | `threads` and `thread_current_reads` | Human-accepted bounded answer; no Finding status or Job state reuse. |
| `finding_contributions` | `findings`, `threads`, optional `resolutions` | Sidecar only; no Markdown or citation rewrite. |
| Case Brief | New spine plus existing `findings`, Page enrichment, Repository coverage, optional Case Pulse | Read projection only. |

Current `sources`, `captures`, `assets`, `documents`, `pages`, `passages`, `processing_runs`, `entities`, compound ledgers, Corkboard tables, review ledgers, `thread_pulls`, `thread_watches`, `thread_watch_runs`, feeds, Scout tables, and `jobs` are not migrated or reinterpreted.

## Alembic strategy

Create one revision:

- file: `src/sourcery/migrations/versions/0011_m1_investigation_spine.py`;
- `revision = "0011_m1_investigation_spine"`;
- `down_revision = "0010_collection_scout"`.

The migration follows the current fixed-snapshot convention:

1. define a local `MetaData` independent of mutable ORM metadata;
2. add parent-table stubs for `cases`, `pages`, and `findings`;
3. create `case_sections`;
4. create `threads`;
5. create `thread_relations`;
6. create `thread_current_reads`;
7. create `thread_current_read_refs`;
8. create `resolutions`;
9. create `thread_state_changes`; and
10. create `finding_contributions`.

Self/composite constraints may be declared in the table snapshots or added after the target table exists, but the final inspected schema must match this document. Upgrade performs no `UPDATE` and reads no Markdown.

Downgrade drops only the eight M1 tables in reverse dependency order. It never alters existing tables or files.

Production rollback normally deploys the pre-M1 application against the additive schema and preserves M1 data; the old application ignores the tables. An explicit Alembic downgrade destroys M1-only history and therefore requires a backup/export and deliberate operator action.

## Backfill policy

The migration creates zero M1 domain rows.

Specifically, it does not create Threads, relations, reads, state changes, Resolutions, or contributions from:

- `cases.research_questions`;
- Finding question/title/content/citations;
- Corkboard cards or edges;
- edge-review proposals or decisions;
- `thread_pulls`;
- `thread_watches` or runs;
- Jobs or Job payloads;
- feeds, Scouts, or collection proposals; or
- Page co-citation or search similarity.

An existing Case immediately has a valid empty Brief and Threads lens. It gains v2 structure only through explicit M1 operations. The Federal Register acceptance fixture creates its Thread and lineage through those public service/API paths after migration.

## Required compatibility and implementation tests

### Migration/schema tests

Add a migration fixture representing a populated `0010_collection_scout` database, then:

- snapshot row counts and representative values from every existing table;
- snapshot known Case IDs/slugs/names/questions/policies, Page IDs/labels, Finding content/timestamps, Jobs, Pulls, Watches, Corkboard/review rows, feed/Scout rows, and Asset paths/hashes;
- upgrade to `0011_m1_investigation_spine`;
- assert all snapshots are identical;
- assert all eight new tables are empty;
- inspect every named check, foreign key, unique constraint, and index above;
- assert Alembic head is `0011_m1_investigation_spine`;
- prove blank database -> head still enables `pg_trgm` and current indexes; and
- prove downgrade removes only the M1 tables.

Update the existing head assertion in `tests/test_ocr_schema.py`; do not weaken its OCR migration tests.

### Case compatibility tests

- Existing full-argument `Repository.create_case` returns the same shape and stable ID.
- Title-only creation stores `name=title` with empty defaults.
- HTTP returns `title` while Repository/MCP compatibility responses retain `name`.
- Title-only then identical full creation fills only empty fields and preserves the ID.
- Full creation then title-only does not erase metadata/policy.
- Conflicting non-empty metadata is not overwritten.
- The new HTTP path reports conflicting non-empty metadata as `409` while direct legacy callers retain their current return-existing behavior.
- HTTP slug collision with a differently spelled stored name returns `409`.
- Empty/slugless Title is rejected.
- No research-question string creates a Thread.
- A title-only Case cannot ingest an unapproved host.

### Investigation-service tests

- Thread creation writes exactly one `NULL -> active` state row atomically.
- Cross-Case Section, parent, relation, Page ref, Finding ref, contribution, and Resolution links fail.
- Self-parent and multi-level hierarchy cycles fail, including a concurrent-cycle test.
- Relation retirement preserves history and permits one later active replacement.
- Current Read revisions are sequential, immutable, and atomic with refs.
- Stale `expected_revision_number` values and appends to non-reopened Resolved/Dead Threads fail with `409`.
- A failed ref leaves no Current Read.
- A Finding ref records hash/time and reports target drift after the cache changes.
- State transition matrix is exact.
- Waiting cannot be created without all user-needed fields.
- Job/Pull/Watch changes do not change Thread state.
- Resolution acceptance requires the latest Current Read and atomically creates the resolved transition.
- Resolution acceptance rejects an unreferenced Current Read in M1.
- Reopening preserves the old Resolution.
- Re-resolution requires a newer Current Read, immediately prior Resolution, and supersession reason.
- Prior Resolution and Finding contribution rows remain unchanged after supersession.
- Contribution add/withdraw never changes `findings` or the Markdown file.
- Legacy Findings with zero contributions remain readable.
- Brief ordering and limits are deterministic and omit unimplemented sections.

### HTTP and MCP tests

- Every route returns the specified envelope/status and maps 400/404/409/422 consistently.
- Existing HTTP routes remain registered and unchanged:
  `/api/cases/{case_id}/coverage`, `/api/cases/{case_id}/pulse`,
  `/api/pages/{page_id}`, `/assets/{sha256}`,
  `/lightbox/pages/{page_id}`, and all Corkboard/recheck routes.
- Existing MCP tools remain registered.
- Existing MCP calls still work with full arguments.
- Optional Case parameters work without changing tool name/field names.
- New evidence-bearing reads retain the untrusted-evidence marker and bounds.
- MCP has no Resolution-acceptance, reopen, or Thread-condition transition tool in M1.

### Existing regression suite

The full existing suite remains a contract, especially:

- `tests/test_intake.py` and `test_manifest.py`;
- `test_extraction_search.py` and `test_lightbox.py`;
- all `test_ocr*.py` and `test_quality.py`;
- `test_findings.py`, `test_compounds_service.py`, and `test_finding_recheck_api.py`;
- all Corkboard and edge-review tests;
- `test_jobs.py`, `test_worker.py`, `test_thread_watch.py`, and `test_pulse.py`;
- `test_feeds.py`, `test_federal_register.py`, `test_scout.py`, and `test_collection_scout.py`; and
- `test_librarian.py` and `test_mcp_server.py`.

No current test is deleted merely because M1 adds a newer concept with a similar name.

## Federal Register regression gates

The checked-in control is:

- Case seed: `cases/federal-register-2025/seed.json`;
- Case slug: `federal-register-opening-2025`;
- existing Finding: `finding_d8dc414f-b7e8-4855-8fc8-bfdd3d7b71e1`;
- checked-in Finding Git-blob SHA-256 at this specification revision:
  `ea0fbdbfaa722b3d08554abfb3873919a12a69ed3e125a4f33d0dd73a325148a`;
- cited Page `page_b38c3f94-5b00-44ea-afd0-a13cf44fe7e8` backed by Asset
  `10d9160931ca95185fe9de1f4897e531f63fd56b7f3c2773ca2b646089573464`; and
- cited Page `page_40931573-c46a-4b5c-b35a-89d039b574c3` backed by Asset
  `f33e2668f00a3b2e3ed3b83cfe7bf77873c96859264b7954bd8ad3da9180e647`.

Automated fixtures may copy the checked-in Markdown and seed matching database rows into an isolated test database; they must not edit the tracked file.

M1 is red if any of the following changes for unchanged pre-M1 data:

- Case ID, slug, `name`, purpose, research questions, or source policy;
- known Document/Page/Passage/Capture/Asset/ProcessingRun IDs or meanings;
- the two Page IDs, document IDs, source labels, Asset hashes, source URLs, or Lightbox URLs;
- search results for the known Finding/Page terms;
- coverage category counts or absence wording;
- native/OCR selection, OCR artifacts, quality/quarantine/failure state, or processing receipts;
- Finding Markdown bytes, cached content/status/citations/path, or recheck stale behavior;
- Corkboard cards, edges, versions, evidence refs, decisions, Pulls, or Watches;
- Job/feed/Scout identity, idempotency, state, result, or historical receipt; or
- any creation of a first-class Thread from a Pull, Watch, edge, Job, Finding, or legacy question.

The gate compares before/after values rather than hard-coding live operational counts that may legitimately grow through the existing feed. The checked-in IDs and file hash above remain exact fixture assertions.

## M1 end-to-end acceptance test

Implement one automated integration test and one deployable verifier using the same scenario.

### Setup

1. Start with schema `0010` plus the Federal Register control Case/evidence/Finding fixture.
2. Snapshot the existing Case, coverage, two Pages, Assets, Finding cache, canonical Finding bytes/hash, relevant Corkboard/Watch/Job receipts, and known search results.
3. Apply `0011`.
4. Assert the snapshot and zero-backfill rules.

### M1 user flow

1. `GET /api/cases/{case_id}` returns the existing Case as `title = "Federal Register — Opening 2025"` without changing `cases.name`.
2. Create Section `"AI risk responses"`.
3. Create active Thread:
   - title: `"Opening-week federal AI risk responses"`;
   - inquiry: `"How were federal agencies addressing AI-related risks in the opening weeks of 2025?"`.
4. Append Current Read revision 1:
   - assessment: the bounded record shows complementary regulatory modes—FDA lifecycle/marketing-submission guidance and FTC action against unsupported automated-compliance claims;
   - uncertainty: this is not a complete classification of every agency or AI action in the corpus;
   - next move: inspect the two exact cited Pages and decide whether the bounded question is resolved;
   - Page refs: the two fixed Page IDs above, each with a concise note.
5. Open both returned Lightbox URLs and assert the same Page/Asset/source receipts.
6. Transition the Thread to Waiting with a concrete decision request, then back to Active. No Job is created or changed.
7. Accept Resolution revision 1 using Current Read revision 1:
   - bounded statement preserves the FDA/FTC distinction;
   - remaining uncertainty preserves the limited classification scope; and
   - stop reason states that the narrow question is answered by exact primary-source examples under existing coverage.
8. Add an active contribution from the existing Finding to that Thread and Resolution. Do not rewrite the Finding.
9. `GET /api/cases/{case_id}/brief` shows:
   - the traceable Current Picture;
   - no false Active entry for the Resolved Thread;
   - no Needs You item after Resolution;
   - the existing Finding with legacy status `verified` and the contribution; and
   - unchanged coverage qualification.
10. Follow Brief -> Finding contribution -> Thread -> Resolution -> Current Read -> Page ref -> unchanged Lightbox.
11. Reopen the Thread, append Current Read revision 2, and accept Resolution revision 2 explicitly superseding revision 1. Assert revision 1 and its original contribution remain inspectable.

### Final assertions

- all pre-M1 snapshots still match;
- the canonical checked-in Finding Git-blob hash remains
  `ea0fbdbfaa722b3d08554abfb3873919a12a69ed3e125a4f33d0dd73a325148a`;
- the Finding cache fields are unchanged;
- exactly one explicit Thread exists for this flow and no legacy record was converted;
- Current Reads 1 and 2 are unchanged and ordered;
- Resolution 2 points to Resolution 1 and uses Current Read 2;
- state history reads `active -> waiting -> active -> resolved -> active -> resolved` after the initial creation row;
- Thread state never mirrors any Job, Watch, or Pull state;
- search, coverage, Lightbox, Finding recheck, Corkboard, Job, feed, Watch, and Scout regression tests remain green; and
- the Case Brief is computed from durable rows and can be rebuilt after process restart.

### Deployable verifier safety contract

The deployable verifier is named `scripts/verify-m1-investigation-spine.py`. Against an existing deployed Case it is read-only by default: it accepts an explicit Case ID (or resolves the exact control slug), prints one bounded JSON receipt, and must not create, update, reopen, resolve, contribute, or otherwise mutate Case, Thread, Finding, Corkboard, Job, Watch, or evidence state. It performs no network acquisition or semantic backfill.

Any state-mutating verification mode requires an explicit opt-in flag and must operate only against an explicitly identified isolated/disposable verification Case. The deployable verifier accepts only a Case with an `m1-disposable-` or `m1-verification-` slug prefix and rejects the canonical Federal Register control Case as a write target. The automated integration test—not the deployed control-Case verifier—remains responsible for exercising the complete M1 write lifecycle, including Resolution reopening and supersession.

## Implementation order

1. Add `0011` and ORM models; prove empty additive migration and constraints.
2. Add Case defaults/fill-only reconciliation and its compatibility tests.
3. Add `InvestigationService` and service-level transaction tests.
4. Add JSON router and HTTP contract tests.
5. Extend Librarian/MCP without authority writes; run MCP registration/compatibility tests.
6. Add the minimal Jinja Case/Thread surfaces.
7. Add the Federal Register integration fixture and deployable verifier.
8. Run the full current suite plus M1 tests.
9. Perform the live Federal Register read-back, including the Finding file hash and exact Lightbox receipts.

Do not begin M2 Claim, Artifact, Research Run, tool, search, worker, or frontend work as part of these steps.

## Compatibility risks and fixed mitigations

| Risk discovered in current behavior | M1 treatment |
| --- | --- |
| A title-only Case reused by a manifest/feed would currently keep empty policy because slug-idempotent creation returns the existing row unchanged. | Fill only stored default-empty fields during an explicit same-name full creation call; never overwrite/merge non-empty policy. |
| Slug normalization can make different Titles collide. | New HTTP creation returns `409` for a different stored name; direct legacy behavior remains compatible. |
| Human/reviewer strings are not authenticated. | Resolution acceptance stays off MCP, is labeled direct attributed acceptance, and does not claim authenticated authority. |
| Initial Finding creation spans filesystem then database rather than one transactional store. | Keep that behavior unchanged and attach lineage only after the Finding exists. Do not widen the cross-store transaction. |
| A referenced Finding can later change under the same Finding ID. | Snapshot cache hash/time on Current Read refs and report drift; do not pretend this is full Finding versioning. |
| Cross-Case Page ownership is not representable with a simple FK because `pages` has no `case_id`. | Enforce through the same joined transactional validation style already used for citations/Corkboard refs, with direct negative tests. |
| Parent FKs do not prevent cycles. | Use Case-scoped transaction locking plus recursive cycle validation. |
| Brief “activity” could be confused with execution. | Order by explicit Thread mutations only and keep Pulse as a separate qualifier. |
| New relation/contribution links can be wrong. | Preserve one-way attributed retirement/withdrawal history; never hard-delete the assertion. |

## Genuinely unresolved beyond M1

M1 has no unresolved schema or API decision that blocks implementation.

The following broader decisions remain deliberately unresolved and must not be smuggled into M1:

1. authenticated user/process identity and generalized Authority Decisions;
2. full Finding revision persistence capable of reconstructing prior canonical narrative, beyond M1's drift hash;
3. Claim/Evidence Relationship/Anchor schemas and how they supersede the narrow reference bridge;
4. Research Run and Job linkage;
5. generalized Artifact and non-PDF capture;
6. meaningful-change/read-tracking and lead/orientation records; and
7. whether a later richer application shell earns a frontend framework change.

These are M2/M3 or later decisions. M1's contracts leave additive paths for them.

## Readiness verdict

**M1 is ready to implement.**

The schema, ownership boundaries, transactions, HTTP/MCP surface, backfill rules, compatibility risks, Federal Register gates, and end-to-end test are concrete. Implementation must stop if the additive migration or Federal Register read-back cannot preserve the existing evidence, Finding, Corkboard, and durable-work contracts.
