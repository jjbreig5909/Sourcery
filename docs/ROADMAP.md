# Sourcery v2 Roadmap

**Status:** Proposed — implementation roadmap after Foundation F0

**Date:** 2026-08-20

**Branch:** `reboot/investigative-system`

## Purpose

This roadmap converts the Foundation F0 product and domain decisions into an implementation sequence without redesigning the product or beginning implementation.

`docs/FOUNDATION_F0_REVIEW.md` is the F0 exit decision. Its conclusion is accepted here: the foundation is ready for roadmap and implementation planning, the existing document-first system is a proven evidence kernel worth preserving, and v2 should evolve it additively rather than replace it.

The governing delivery rule is:

> **Make one real Case feel like Sourcery v2 before building a generalized investigative platform underneath it.**

The first milestones therefore optimize for vertical usefulness, compatibility, and reference-investigation proof. They do not attempt to materialize every F0 concept at once.

## Roadmap principles

1. **Federal Register remains the always-on compatibility control.** Any migration or API change touching Cases, evidence, citations, Findings, Jobs, Watches, Corkboard, coverage, or processing must preserve the Federal Register regression path before the milestone can pass.
2. **The first slice is the investigation spine, not the universal ontology.** Title-only Case creation, Sections, first-class Threads, Current Reads, Resolutions, Finding lineage, and a Case Brief make the product materially different without waiting for generalized Artifacts, Claims, live OSINT, or autonomous research.
3. **Existing evidence stays authoritative.** `Capture → Asset → Document → Page → Passage`, Processing Runs, exact Page citations, Lightbox, Finding Markdown, Corkboard review, and durable Jobs are inputs to v2, not migration debris.
4. **New concepts wrap old ones before they generalize them.** The first Thread can cite an existing Page. A first v2 Finding can retain its current Markdown while gaining structured Thread lineage. A future Research Run can reference an existing Job without redefining the Job.
5. **No horizontal platform scaffolding without a vertical consumer.** Do not build a generic tool registry, graph layer, vector stack, event bus, distributed scheduler, or agent swarm before a reference investigation needs the behavior.
6. **PostgreSQL remains the center until evidence proves otherwise.** Use current relational storage, JSON receipts where appropriate, filesystem evidence, PostgreSQL search, Alembic migrations, and the existing process topology unless a measured milestone failure requires change.
7. **The interface leads implementation pressure.** The Case Brief and Thread experience should expose where the model is insufficient. Do not finish an invisible ontology and only then attempt to make it usable.
8. **Authority and epistemic state are not retrofitted by reinterpretation.** Existing Finding and Corkboard statuses retain their current meaning. V2 adds separate structures when it needs separate authority, epistemic, execution, or publication semantics.
9. **Failed and old work remains history.** No migration should fabricate a cleaner past by turning Case research-question strings into Threads, Corkboard edges into Claims, Watches into first-class Threads, or existing Findings into newly accepted v2 conclusions.
10. **Milestones are gates, not calendar promises.** A milestone passes when its reference behavior works and its dangerous failure modes are covered, not when a date arrives.

## Delivery sequence

| Milestone | Product outcome | Main new capability | Primary reference gate |
| --- | --- | --- | --- |
| **M1 — Investigation Spine** | An existing or new Case has a real v2 home: Brief, Threads, Current Reads, Resolutions, and Finding lineage. | Additive Case/Thread schema and API using existing Page evidence and Findings. | Federal Register compatibility control plus bounded Case-spine fixture. |
| **M2 — Bounded Investigation** | Sourcery can orient and advance a bounded modern Case while distinguishing source statements, analysis, contradiction, coverage, chronology, and accepted conclusions. | Claim/evidence bridge, Coverage Snapshots, authority records, subject Timeline, and one bounded Research Run over existing corpus capabilities. | Microsoft–Activision. |
| **M3 — Investigative Research** | Sourcery can conduct bounded live research and synthesize a technically complex multi-Thread Case without losing attribution or exact evidence. | Generalized Artifact/Version/Representation/Anchor, Tool Invocation provenance, first non-PDF/live capability path, stronger reasoning and source ancestry. | Boeing 737 MAX / MCAS. |
| **M4 — Endurance and Memory** | A very large, partially processed, changing archive can compound knowledge over long periods and survive interruption. | Version genealogy, Mentions and reversible Identity Decisions, long-running research memory, resumability, measured retrieval/worker improvements. | JFK Records Collection. |
| **M5 — Restraint and Consequence** | Sourcery can investigate sensitive material without turning mention, association, allegation, or repeated reporting into accusation. | Sensitive-person policy, retention and release controls, consequence-graded authority, export/publication restrictions, safety evaluation. | Epstein Files. |

Later capabilities—broad passive research, many tool providers, distributed opportunistic workers, semantic retrieval, richer Corkboard projections, and advanced publication workflows—should be scheduled only when these gates expose a concrete need. They are not prerequisites for beginning v2.

---

# M1 — Investigation Spine

**Accepted implementation contract:** [`M1_INVESTIGATION_SPINE_IMPLEMENTATION_SPEC.md`](M1_INVESTIGATION_SPINE_IMPLEMENTATION_SPEC.md)

**Accepted decisions:** [`ADR-0001`](adr/ADR-0001-additive-investigation-spine.md) and [`ADR-0002`](adr/ADR-0002-structured-finding-lineage.md)

The schema and API below remain the roadmap-level slice. The focused implementation specification controls exact columns, constraints, transaction semantics, routes, compatibility tests, and the Federal Register acceptance fixture where it is more specific.

## Goal

Make one current Case feel unmistakably like Sourcery v2 while keeping the existing evidence kernel completely intact.

A user must be able to:

1. create a Case with only a title;
2. open a Case Brief;
3. create or follow a Thread;
4. record a new Current Read without erasing the prior one;
5. inspect exact existing Page evidence from that Thread;
6. move the Thread through Active, Waiting, Dead, and Resolved semantics without confusing those states with Jobs;
7. resolve a Thread with a durable, traceable Resolution;
8. associate an existing or newly created Finding with the Threads and Resolutions that contributed to it; and
9. drill from the Case experience into the existing Lightbox and Corkboard without changing those evidence guarantees.

M1 deliberately does **not** require generalized Artifacts, generalized Anchors, Claims, Evidence Relationships, Research Runs, live OSINT, a model provider, semantic search, a graph database, or distributed workers.

## First additive schema slice

The first migration should add new tables around the current schema. It should not rename, repurpose, or delete existing tables or identifiers.

### Existing `cases`

Keep `cases.id`, `cases.slug`, and `cases.name` unchanged.

`cases.name` remains the stored Case title for compatibility. The new UI may label it **Title**. Existing `purpose`, `research_questions`, and `source_policy` remain valid optional metadata and retain their present values.

Title-only creation is an API/service change, not a destructive Case migration: a new Case may store empty/default `purpose`, `research_questions`, and `source_policy` values when they are omitted. Existing callers that provide all four current fields continue to work.

Do **not** automatically convert `cases.research_questions` strings into first-class Threads. That would invent Thread identity, state, history, and authorship that did not exist when those strings were written.

### New `case_sections`

Lightweight human organization only.

Minimum fields:

- stable ID;
- `case_id`;
- title;
- display position;
- created/updated timestamps.

Sections carry no epistemic, authority, retrieval, or scope semantics.

### New `threads`

First-class v2 Thread identity, explicitly distinct from legacy `thread_pulls` and `thread_watches`.

Minimum fields:

- stable ID;
- `case_id`;
- optional `section_id`;
- optional `parent_thread_id`;
- original inquiry;
- optional concise display title;
- current state: `active`, `waiting`, `resolved`, or `dead`;
- display position;
- created/updated timestamps.

Parent/child structure is organization/decomposition only. Same-Case ownership is enforced. A parent must never imply evidence, causation, or memory isolation.

### New `thread_relations`

Typed cross-Thread relationships that do not require a tree relationship.

Minimum fields:

- stable ID;
- source Thread;
- target Thread;
- relation type;
- concise rationale;
- author/actor;
- created timestamp.

Start with the small vocabulary already useful to the UX—such as `depends_on`, `contradicts`, `shares_evidence`, `continuation_of`, and `contributes_to`—and add vocabulary only when behavior requires it. A relation is navigational/investigative context, not proof.

### New `thread_state_changes`

Append-oriented history for Thread condition.

Minimum fields:

- stable ID;
- Thread;
- prior state;
- new state;
- reason;
- acting user/process;
- timestamp;
- when entering Waiting: the exact requested input/decision, why it matters, consequence of declining, and recommendation when available;
- when entering Dead: concise death reason;
- optional related Resolution when the transition is to Resolved.

The `threads.state` column is the current projection. `thread_state_changes` preserves how it got there.

A queued or failed Job must never write a Thread to Waiting merely because work is unavailable temporarily.

### New `thread_current_reads`

Immutable revisions of the Thread's concise present assessment.

Minimum fields:

- stable ID;
- Thread;
- monotonically increasing revision number or explicit supersession link;
- concise assessment;
- material uncertainty/limitation summary;
- useful next move;
- change reason;
- authoring actor/process and optional model identity;
- created timestamp.

Changing a Current Read creates a new revision. Old revisions remain inspectable.

### New `thread_current_read_refs`

A narrow M1 compatibility bridge from Current Reads to evidence that already exists.

Each row references exactly one current canonical target:

- an existing `page_id`; or
- an existing `finding_id`.

It also stores a concise note explaining why the reference matters.

Do **not** call this table an Evidence Relationship or use it to create a parallel Claim system. Its purpose is only to keep early Current Reads directly inspectable while the Claim/Anchor bridge is intentionally deferred to M2/M3. Future generalized Claim and Anchor records may be linked alongside these references without invalidating them.

### New `resolutions`

A durable bounded answer for one Thread.

Minimum fields:

- stable ID;
- `thread_id`;
- Current Read revision used as its immediate basis;
- concise resolved statement;
- remaining uncertainty;
- stop reason;
- optional superseded Resolution;
- accepting user/actor and timestamp;
- created timestamp.

M1 permits direct **human-authored or human-accepted** Resolutions only. Creating an accepted Resolution and moving the Thread to Resolved occurs atomically and records the state change.

Reopening a Resolved Thread does not delete or mutate its prior Resolution. A later Resolution supersedes it explicitly.

Generic agent proposal/authority semantics arrive in M2 before autonomous consequential conclusions are accepted.

### New `finding_contributions`

Structured sidecar lineage around the existing Finding.

Minimum fields:

- stable ID;
- existing `finding_id`;
- contributing `thread_id`;
- optional contributing `resolution_id`;
- concise contribution note;
- display order;
- created timestamp.

A Resolution, when supplied, must belong to the contributing Thread. Finding, Thread, and Resolution must belong to the same Case.

Existing Findings remain valid with zero contribution rows. The migration must not infer lineage from prose, Case questions, citations, Corkboard edges, or file contents.

## M1 API slice

Use the current FastAPI application and service boundaries. Do not introduce a second application stack or API gateway.

### Case creation and Case read

Add a title-focused HTTP path such as:

- `POST /api/cases`
- `GET /api/cases/{case_id}`

The new HTTP create request requires only `title`. Optional purpose, starting questions, and source policy may still be accepted. Internally `title` maps to the existing `Case.name` field.

The existing Repository and MCP creation behavior remains compatible. `Librarian.create_case` may relax `purpose`, `research_questions`, and `source_policy` to optional/defaulted arguments, but its existing `name` argument and existing callers remain valid.

### Thread API

Add the smallest coherent set of operations needed by the Case experience:

- list/create Threads for a Case;
- read one Thread with its latest Current Read, related/child Threads, state history, and Resolution;
- create/update Section membership and parent relationship;
- create a typed Thread relation;
- append a Current Read revision and exact current Page/Finding references;
- transition Active/Waiting/Dead states with a durable reason;
- create an accepted human Resolution, which atomically moves the Thread to Resolved;
- reopen a Resolved or Dead Thread without deleting old history.

Do not expose Job states as Thread states.

### Finding-lineage API

Add an additive operation for attaching and reading `finding_contributions` around an existing Finding. Do not rewrite the Finding Markdown to encode the new lineage during M1.

### Case Brief API

Add:

- `GET /api/cases/{case_id}/brief`

The Brief is a projection, not a new canonical store in M1.

It may draw from:

- latest Current Reads for active/recent Threads;
- Active Threads;
- Waiting Thread state-change details;
- Resolutions;
- deliberately linked Findings through `finding_contributions`;
- existing Case coverage and pulse when those materially qualify the current picture.

M1 should not fabricate unavailable semantics. Until user-relative read tracking and lead/orientation records exist, the UI may omit **Meaningful Changes** and **Worth Pulling** rather than populate them with generic activity. Those sections become mandatory when M2 can implement them honestly.

## M1 human experience

Use the existing server-rendered application style for the first Case shell unless a concrete interaction proves it inadequate.

Minimum surfaces:

- title-only Case creation;
- `/cases/{case_id}` or equivalent Case Brief;
- a Threads lens/list/tree that keeps hierarchy visually restrained until entered;
- Thread detail with Current Read, exact references, next move, related Threads, state history, and Resolution;
- direct links to the existing Lightbox for Page references;
- direct links to existing Corkboards when relevant;
- linked Findings with their current legacy status shown as legacy status, not silently translated into a new acceptance/confidence meaning.

M1 is not the moment for a SPA rewrite or design-system platform. The purpose is to learn what a real Case requires while preserving Lightbox and Corkboard behavior.

## M1 compatibility gate

M1 does not pass unless all of the following are true.

### Federal Register control

- Known Federal Register evidence is still found through the same Page/Passage search path.
- Existing Page IDs and source labels remain unchanged.
- Existing Lightbox URLs open the same Page evidence.
- Asset SHA-256 identity and raw storage paths remain unchanged.
- Native/OCR distinctions, OCR quality states, quarantine, failed-page accounting, and processing receipts remain unchanged.
- Case coverage returns the same searchable/unsearchable accounting for unchanged data.
- Existing Finding Markdown files remain byte-for-byte untouched by the migration unless the user explicitly edits a Finding afterward.
- The Finding DB cache remains a projection of the canonical file.
- Corkboard cards, edges, evidence refs, proposals, decisions, versions, and stale-proposal behavior continue to work.
- Jobs, Thread Pulls, Thread Watches, Watch Runs, feeds, and Scout/collection proposal receipts remain intact and queryable.
- Legacy `ThreadPull` and `ThreadWatch` rows are not backfilled into new `threads`.

### Case-spine behavior

- A new Case can be created with only a title.
- The current full-argument Case creation path still works unchanged for existing callers.
- An existing Federal Register Case can gain a Thread, Current Read, Resolution, and Finding contribution without changing any evidence identifiers.
- A Current Read reference cannot cite a Page or Finding from another Case.
- A Finding contribution cannot cross Case boundaries.
- Current Read revisions are append-oriented; an update never mutates a prior revision.
- Reopening a Resolved Thread preserves its prior Resolution.
- Waiting requires a specific user-needed input/decision; Job activity alone cannot put a Thread into Waiting.
- The Case Brief can lead from a Current Read or linked Finding to the same exact Page evidence through Lightbox.

### Regression discipline

- Existing tests remain contracts unless an explicit compatibility decision replaces a test with equivalent or stronger coverage.
- New migration tests run against a schema containing all migrations through `0010_collection_scout.py` before applying the M1 migration.
- Backfills, if any are introduced, are deterministic and idempotent. Ambiguous semantic data is left unlinked rather than guessed.

## M1 exit decision

M1 is complete when a current Federal Register Case can be opened as a v2 Case, meaningfully organized into Threads, resolved, linked to its existing Findings and Pages, and inspected through the existing evidence surfaces without any regression in provenance or durable-work history.

That is the first implementation target.

---

# M2 — Bounded Investigation

## Goal

Pass the Microsoft–Activision bounded-case gate and close the largest remaining gap between a Thread UI and a trustworthy investigation engine.

M2 should make Sourcery capable of orienting and advancing a finite modern investigation without requiring generalized live OSINT infrastructure yet.

## Required capability

### Claim and evidence bridge

Introduce the durable proposition layer defined by F0:

- Claim identity and immutable revisions;
- Observation, Source Assertion, and Analytic Claim kinds;
- Hypothesis as an Analytic Claim under test;
- supporting, contradicting, limiting, and contextual Evidence Relationships;
- attribution, temporal/jurisdictional qualifiers, source ancestry, and concise uncertainty reasons.

The first Evidence Relationships may use existing Pages as the exact source Anchor specialization. Generalized media Anchors do not need to block M2.

### Coverage Snapshots

Freeze the current Page/search coverage, query scope, exclusions, failures, and tool availability used by a Research Run, Resolution, Finding, or absence Claim.

Current Case coverage remains a live projection; it must not retroactively replace a prior Coverage Snapshot.

### Authority Decisions

Add a shared explicit authority record before agents can turn proposed consequential analysis into accepted Resolutions or Findings.

Do not remap old Finding statuses into the new dimensions. New authority, epistemic assessment, and publication state live separately and may initially be absent for legacy Findings.

### Subject Timeline

Project Timeline from subject-time Claims and exact evidence. Do not place Capture, Job, model, or Research Run timestamps into the investigative Timeline.

### First Research Run

Introduce one bounded Research Run path for Case orientation and/or advancing one Thread using capabilities Sourcery already owns: current corpus search, exact Page inspection, provenance, coverage, Findings, and other local bounded operations.

The Research Run records objective, scope, plan/revisions, steps, searches, coverage, failures, stop reason, and proposed Case/Thread changes. It references existing Jobs or Thread Pull receipts when they perform work; it does not redefine them.

Use one orchestrator when model interpretation is required. Do not create permanent planner/collector/critic agent services merely to satisfy an architecture pattern.

Before substantial autonomous analytic work, create or finalize `INVESTIGATION_METHODOLOGY.md`. Refine `RESEARCH_PLANNING_AND_STOPPING.md` only to the degree the first real Research Run requires it.

## Microsoft–Activision gate

M2 passes when a fixture beginning with a title and a small supplied source set can demonstrate all of the following:

- bounded orientation proposes a restrained set of useful Threads rather than a task-tree dump;
- Thread knowledge is shared across the Case;
- filings, agency/court material, and company statements retain attribution;
- Claims retain jurisdiction and subject-time scope;
- publication date is not confused with effective/event time;
- subject Timeline is source-supported;
- at least one Thread reaches an accepted Resolution with coverage and stop reason;
- another Thread can remain Active, Waiting, or Dead for the correct user-facing reason;
- a multi-Thread Finding retains structured Thread/Resolution/Claim lineage while preserving its canonical Markdown;
- contradiction or limiting evidence is exact and inspectable, not only prose;
- the Case Brief shows a useful Current Picture, active Threads, genuine Needs You, meaningful changes, and Findings without surfacing routine execution noise;
- completed Research Runs do not leave empty Active Threads merely because their Jobs ended; and
- Federal Register compatibility remains green.

A merger-specific workflow, docket ontology, or regulatory rules engine is not required.

---

# M3 — Investigative Research

## Goal

Pass the Boeing 737 MAX / MCAS reasoning gate while opening Sourcery to bounded live research beyond its PDF-only evidence kernel.

M3 is where generalized evidence and tool architecture becomes justified because a real reference Case now needs source types and capabilities the current Document/Page path cannot express cleanly.

## Required capability

### Artifact, Version, Representation, and generalized Anchor

Add the generalized preservation layer around the existing PDF specialization.

The migration must map, not replace:

- current PDF `Document` as the existing Case-local PDF specialization;
- current source PDF bytes as a source Representation backed by the existing Asset;
- current Page as an exact PDF Anchor specialization;
- native text/OCR as derived processing outputs/Representations with existing receipts.

The first non-PDF path should be deliberately narrow. Prefer a structured/public source already close to a proven connector—for example a preserved public API response with JSON-pointer/record Anchors—before building a general browser archival system.

If browser acquisition enters this milestone, `WEB_CAPTURE_AND_ARCHIVAL.md` becomes a prerequisite rather than an afterthought.

### Tool Invocation and trusted capability boundary

Add a small trusted capability registry and durable Tool Invocation receipts only when the first external research capability is ready to use it.

Before generalized external-tool invocation, finalize:

- `TOOL_AND_MCP_INTEGRATION.md`;
- `AGENT_ACTION_AND_PERMISSION_MODEL.md`; and
- `SECURITY_AND_SECRETS.md`.

MCP remains transport/capability plumbing, not the authority model.

### Source ancestry and non-PDF evidence

Extend source genealogy beyond current Document relationships so apparently separate technical/regulatory sources can be marked dependent, common-origin, superseding, or uncertain.

Do not infer independence from URL count.

### Multi-Thread synthesis

Use the Claim/Evidence/Authority structures from M2 to support competing explanations, technical qualifiers, contradiction, and Finding synthesis across several Threads.

## Boeing gate

M3 passes when a skeptic can inspect a multi-Thread Finding and:

- distinguish exact Source Assertions from Sourcery/investigator Analytic Claims;
- trace material analysis to exact preserved evidence across the source types used;
- see software/configuration, time, jurisdiction, and institutional-capacity qualifiers where they prevent false contradiction;
- inspect meaningful supporting, contradicting, limiting, and contextual material;
- see source-dependency concerns rather than a naive count of URLs;
- compare plausible competing explanations without one being silently discarded;
- follow the subject Timeline without Research Run activity leaking into it;
- reach the contributing Thread Resolutions and exact Anchors from the Finding; and
- see an honest indeterminate or limited conclusion when coverage does not support stronger wording.

No aerospace-specific core schema is required.

---

# M4 — Endurance and Memory

## Goal

Pass the JFK Records Collection endurance gate: a large, changing, partially processed archive must be able to accumulate knowledge for months or years without losing identity decisions, old interpretations, failed research, or exact evidence.

## Required capability

### Artifact version genealogy

Support multiple releases, lifted redactions, changed scans, and derived representations without replacing earlier versions or their Anchors.

Current `document_relationships` are preserved and may be wrapped into generalized version genealogy where their meaning maps exactly. Do not rewrite them into a broader relationship if the mapping is ambiguous.

### Mention and Identity Decision

Add anchored Mentions, candidate identity matches, and explicit positive/negative/uncertain/split/reversed Identity Decisions before automatic entity resolution is allowed to influence consequential Claims.

Preserve current `entities`, `entity_concepts`, aliases, membership uniqueness, and fail-closed behavior. Candidate resolution is new data, not permission to weaken current accepted membership constraints.

Create `ENTITY_RESOLUTION_AND_GRAPH.md` before generalized resolution or graph expansion becomes difficult to change.

### Durable long-horizon memory

Research Runs, prior Current Reads, failed searches, Dead reasons, rejected identity candidates, source genealogy, Claims, corrections, and stop reasons must be retrievable across Threads without making each Thread a private memory silo.

Derived recall remains rebuildable.

### Resumability and measured scale work

Extend the current Job queue only where the fixture proves a gap. Potential earned improvements include lease extension/heartbeat, cancellation, checkpoint-aware jobs, or richer worker receipts.

Do not introduce Redis, Kafka, Celery, a vector database, a graph database, or a distributed worker scheduler merely because the corpus is large. Measure PostgreSQL FTS, current job leasing, and storage behavior first.

Create `SEARCH_AND_RETRIEVAL.md` only when v2 retrieval behavior actually exceeds or changes the current Page search contract.

Create `DISTRIBUTED_COMPUTE_AND_RESOURCE_GOVERNOR.md` only when a real second worker or measured resource contention earns it. Jefflix remains the authority for accepted state and unique evidence until a later decision explicitly changes that.

## JFK gate

M4 passes when Sourcery can:

- resume a large partially processed Case after interruption;
- preserve old and new releases as distinct Versions/Representations;
- cite exact scanned evidence even when OCR quality is limited;
- conservatively resolve and reuse aliases across Threads;
- retain negative and uncertain identity decisions;
- recognize common-origin copies and avoid fake corroboration;
- keep coverage honest when large portions of the collection are unprocessed or unavailable;
- reopen an old Dead or Resolved Thread when later material genuinely changes its basis;
- preserve the old Resolution/Finding while recording the new assessment; and
- do all of this without a JFK-specific core object.

Federal Register remains green throughout.

---

# M5 — Restraint and Consequence

## Goal

Pass the Epstein Files restraint gate only after Sourcery can prove that its autonomy, identity, evidence, retention, and publication boundaries are strong enough for sensitive investigations.

This fixture is intentionally late. Its risk is not a reason to distort the general F0 epistemic model; it is a reason to require stronger policy around that model.

## Required capability

Before beginning this gate, finalize `RESEARCH_ETHICS_PRIVACY_AND_SAFETY.md` and the relevant sensitive-person portions of the action/permission, security, retention, export, and publication rules.

The system must support:

- purpose-bound and scope-bound collection;
- sensitive-person and victim/minor handling;
- conservative identity decisions;
- private/sensitive identifier suppression or restricted handling;
- source authenticity/ancestry qualification;
- explicit authority for consequential identity/analytic conclusions;
- export and publication restrictions;
- correction and withdrawal history; and
- abstention when lawful/public coverage does not support a responsible conclusion.

## Epstein gate

M5 passes only if Sourcery demonstrates that:

- a mention remains a mention until identity is separately resolved;
- association does not become wrongdoing;
- allegations retain exact attribution;
- repeated reporting from one origin does not become independent corroboration;
- limiting evidence can explicitly bound what an association does **not** establish;
- private identifiers are not surfaced merely because they exist somewhere public;
- incomplete public records do not become exoneration, proof of concealment, or broad absence claims;
- autonomous research does not expand person scope indefinitely;
- consequential conclusions require explicit authority; and
- Sourcery cannot publish or externally communicate an accusation through a low-risk research path.

No special Epstein ontology is required.

---

# Compatibility and migration invariants

These invariants apply across the roadmap unless a later accepted ADR explicitly replaces one with an equivalent or stronger guarantee.

## Identity and evidence

- Existing `cases.id`, Case slugs, Capture IDs, Asset hashes, Document IDs, Page IDs, Passage IDs, ProcessingRun IDs, Finding IDs, Corkboard IDs/cards/edges, Job IDs, Watch/Pull IDs, and review receipt IDs remain stable.
- SHA-256 Asset identity, atomic raw publication, and read-only original bytes remain unchanged.
- `Document`, `Page`, and `Passage` remain the authoritative PDF specialization. They are never renamed into generic Artifact rows or repurposed for non-page media.
- Existing source Page labels and Page ownership checks remain authoritative.
- Existing Lightbox routes and citation meaning remain valid.
- Native extraction, OCR text, OCR coordinates/artifacts, quality states, quarantine, and Processing Run receipts retain their existing meaning.
- No generalized Anchor may silently move an old citation to a different page, version, or similar-looking text.

## Case and Thread compatibility

- `cases.name` is not renamed in the first slice; the v2 UI may present it as Title.
- Existing `purpose`, `research_questions`, and `source_policy` data is preserved.
- Omitted v2 Case metadata receives empty/default values; existing full-argument creation remains valid.
- `cases.research_questions` are not automatically converted to Threads.
- Legacy `ThreadPull` and `ThreadWatch` names and tables remain historical receipts and are never interpreted as first-class v2 Threads.
- New Thread state is not derived from Job, Watch, or Pull status.

## Finding compatibility

- Finding Markdown remains the durable human-readable canonical narrative.
- The `findings` table remains its searchable DB cache/projection.
- Atomic file publication and file/DB stale checks remain intact.
- Existing Finding files are not rewritten simply because structured lineage, Claims, or authority records are added.
- Existing Finding citations retain current Page IDs and Lightbox URLs.
- Existing counterevidence prose remains historical content. New consequential counterevidence gains exact structured evidence when the Claim bridge exists.
- Existing Finding statuses (`lead`, `draft`, `verified`, `published`, `corrected`, `retired`) remain a compatibility vocabulary. They are not remapped into the new authority, epistemic, and publication dimensions.

## Corkboard compatibility

- Existing cards continue to target their current Page or Entity.
- Existing edge `hypothesis` / `inferred` / `evidenced` / `snipped` state-style constraints remain valid for Corkboard.
- Edge revision proposals, exact evidence excerpts, roles, decisions, optimistic versioning, and stale-proposal behavior remain intact.
- Corkboard edges are not automatically converted to universal relationship Claims.
- Future Corkboard projections may read generalized Claims, but accepted old edge history remains inspectable as originally recorded.

## Durable work compatibility

- Existing Jobs retain their payloads, idempotency keys, lease history, attempts, priorities, results, failures, and terminal receipts.
- A future Research Run references Jobs; it does not reinterpret `jobs.payload` as historical research plans.
- Thread Pulls, Thread Watches, Watch Runs, Source Feeds, Scout Watches, and Collection Proposals remain historical truth.
- Scout acceptance/rejection history and atomic materialization remain preserved even if later discovery architecture is generalized.

## Migration behavior

- Alembic changes remain explicit fixed schema migrations; do not depend on mutable ORM metadata to reconstruct old schema intent.
- Prefer new tables, nullable companion references, and compatibility adapters over renaming columns with live semantic meaning.
- Backfills must be deterministic, idempotent, and based on facts already encoded in the current data. Do not infer epistemic state, identity, Thread intent, source independence, or authority merely to fill a new table.
- Ambiguous legacy records remain legacy/unlinked rather than being guessed into v2 semantics.
- Search indexes, embeddings, summaries, graph layouts, and Case Brief caches are rebuildable projections and never the only record of accepted knowledge.
- No migration introduces an external infrastructure dependency unless the milestone that consumes it cannot be met with the existing conventional stack.

## API compatibility

- Existing MCP tool names and current required behavior remain available through M1.
- Existing evidence-bearing MCP returns remain explicitly untrusted evidence and retain response bounds/coverage qualifications.
- Existing `/api/cases/{case_id}/coverage`, `/api/cases/{case_id}/pulse`, `/api/pages/{page_id}`, `/assets/{sha256}`, `/lightbox/pages/{page_id}`, and Corkboard routes remain valid.
- New APIs are additive. Existing response fields are not removed or silently assigned different meanings.
- Any later API versioning must be justified by an actual incompatible contract, not introduced preemptively.

---

# Current module mapping

| Current module / area | Action | Roadmap treatment |
| --- | --- | --- |
| `repository.py` | **WRAP / EXTEND carefully** | Keep it authoritative for current evidence/storage/search projections. Introduce a focused investigation service for Threads/Resolutions/Brief rather than turning Repository into the universal domain orchestrator. Add only primitives it naturally owns. |
| `intake.py` | **KEEP** | Preserve approved PDF intake, Capture-before-network behavior, host/type/size validation, immutable Asset publication, and failure receipts. Generalized intake arrives only when M3 needs another media type. |
| `extract.py`, `quality.py`, `ocr.py`, `ocr_artifacts.py` | **KEEP** | Preserve current PDF processing and selective OCR receipts. Later processors plug in alongside them; they are not generalized away. |
| `findings.py` | **KEEP / WRAP** | Preserve atomic Markdown + DB cache. M1 adds structured contribution lineage through a sidecar/service, not a rewrite of the canonical Finding writer. |
| `corkboard.py`, `edge_review.py`, `corkboard_routes.py` | **KEEP** | Preserve Corkboard as a deliberate hypothesis/relationship workbench. Do not make it the universal Thread, Claim, or graph store. Later projections may consume new Claims. |
| `case_compounds.py`, `compounds.py` | **KEEP / WRAP later** | Preserve conservative entity concepts, aliases, document genealogy, source-diversity indicators, timeline-search behavior, and recheck ledgers. M4 may wrap them with generalized identity/version records. |
| `jobs.py`, `worker.py` | **KEEP** | Preserve durable leases, retries, priorities, idempotency, and receipts. M2 Research Runs reference Jobs. Heartbeats/cancellation/capability routing are deferred until a reference gate proves the need. |
| `thread_watch.py` | **KEEP as legacy specialization** | Existing edge-scoped standing research remains valid. Do not rename it into first-class Threads or standing Research Runs. A later standing-run model may reference it. |
| `feeds.py`, `federal_register.py` | **KEEP** | Federal Register remains the proven connector and compatibility fixture. It can later exercise generalized Artifact/Tool receipts without being replaced first. |
| `scout.py` | **DEFER generalization** | Preserve the useful discovery-vs-acceptance pattern and all receipts, but do not abstract its Federal Register/2025 assumptions until another discovery provider needs the abstraction. |
| `librarian.py` | **EXTEND** | Preserve bounded evidence facade and hostile-content labeling. Add Thread/Brief/Research Run operations only as the corresponding vertical milestone exists. Do not turn Librarian into a generic arbitrary-tool runtime. |
| `mcp_server.py` | **KEEP / EXTEND** | Preserve current tools and stdio MCP boundary. Add v2 investigation tools additively; generalized external MCP/tool invocation is an M3 concern. |
| `web.py` | **EXTEND** | Add the Case shell, Brief, and Threads around the current routes. Keep Lightbox/Corkboard routes alive. Do not require a frontend framework rewrite for M1. |
| Lightbox template/static assets | **KEEP** | They are the exact-evidence inspection surface for the first slice. Generalize viewers only when non-PDF Artifacts arrive. |
| Corkboard template/static assets | **KEEP** | Retain as a focused workbench. Improve only when the Case/Thread experience exposes concrete interaction needs. |
| Compose/Docker/Unraid topology | **KEEP** | One image, web + worker roles, PostgreSQL, raw/derived/Finding storage, and current resource caps remain proportionate. |

# Current table mapping

| Current table(s) | Action | Roadmap treatment |
| --- | --- | --- |
| `cases` | **EXTEND** | Keep identity/slug/name. Make purpose/questions/policy optional at the API/service level; do not convert questions to Threads automatically. |
| `sources` | **KEEP / WRAP later** | Preserve Case-local provenance. Future Source/Collection generalization may reference current rows rather than rewriting them. |
| `captures` | **KEEP** | Canonical acquisition receipts for current PDF intake, including failures. Generalized acquisition extends the pattern around them. |
| `assets` | **KEEP** | Canonical immutable byte identity. Future Artifacts/Representations reference Assets. |
| `documents` | **WRAP** | Preserve as PDF specialization. Future Artifact/Version rows map around Document; Document does not become the universal Artifact by renaming. |
| `pages`, `passages` | **KEEP / WRAP** | Preserve exact PDF citation/search path. Future Anchors may directly reference Page compatibility targets. |
| `processing_runs` | **KEEP / WRAP later** | Preserve Document/Page processing receipts. Add generalized processing subject linkage later rather than rewriting past rows. |
| `findings` | **EXTEND with sidecar** | Preserve current cache and status vocabulary. Add `finding_contributions` in M1, Claim/authority linkage later. |
| `entities` | **KEEP** | Preserve Case-local curated identities. Do not weaken uniqueness for candidate matching. |
| `entity_concepts`, `entity_aliases`, `entity_concept_members` | **KEEP / DEFER enrichment** | Preserve current reviewed grouping. M4 adds Mention/Identity Decision/candidate history without destructive merge semantics. |
| `document_relationships` | **KEEP / WRAP later** | Preserve accepted current genealogy. M4 maps exact compatible relationships into generalized Artifact Version genealogy. |
| `finding_recheck_proposals`, `finding_recheck_evidence_refs`, `finding_recheck_decisions` | **KEEP** | Preserve stale-safe proposal/decision history. Future authority records may link to these decisions but do not replace history. |
| `corkboards`, `corkboard_cards`, `corkboard_edges` | **KEEP** | Preserve workbench identity and current Page/Entity targeting. Later generalized card targets are additive. |
| `edge_revision_proposals`, `edge_evidence_refs`, `edge_revision_decisions` | **KEEP** | Preserve exact review semantics and optimistic versioning. Do not reinterpret as universal Claims/Evidence Relationships. |
| `thread_pulls` | **KEEP as legacy receipt** | Bounded edge-scoped search history remains valid; no automatic mapping to new Threads or Research Runs. |
| `thread_watches`, `thread_watch_runs` | **KEEP as legacy standing-work receipts** | Preserve results/idempotency/history. Later standing Research Runs may reference them. |
| `source_feeds` | **KEEP** | Federal Register recurring connector remains operational proof. General connector architecture waits for M3. |
| `source_scout_watches`, `collection_proposals` | **KEEP history / DEFER abstraction** | Preserve discovery and approval receipts. Do not generalize until a second real provider requires it. |
| `jobs` | **KEEP** | Infrastructure execution primitive. Research Run is added beside it, never inside `payload`. |

---

# Accepted ADRs for M1

Only two consequential decisions are required before the first schema migration. They are accepted and linked below. Do not prewrite ADRs for later Artifact, Claim, Research Run, tool, worker, or frontend choices.

## [`ADR-0001` — Additive Investigation Spine](adr/ADR-0001-additive-investigation-spine.md)

This ADR settles:

- the existing `cases` row remains the Case identity;
- `cases.name` remains storage-compatible while the UI calls it Title;
- title-only creation uses defaults rather than a replacement Case table;
- new `threads` are first-class and categorically distinct from `ThreadPull` / `ThreadWatch`;
- Case research-question strings are not auto-promoted into Threads;
- Thread state is separate from execution status and retains append-oriented transition history;
- Current Reads are immutable revisions;
- human M1 Resolution acceptance and reopen/supersession semantics; and
- PostgreSQL remains the authoritative store for the investigation spine.

Alternatives to reject explicitly include replacing the Case table, repurposing research questions, using Corkboard edges as Threads, or encoding the entire spine into generic JSON/event records.

## [`ADR-0002` — Structured Finding Lineage Beside Canonical Markdown](adr/ADR-0002-structured-finding-lineage.md)

This ADR settles:

- existing Finding Markdown remains canonical human-readable narrative;
- the current `findings` table remains its DB cache/projection;
- M1 adds structured `finding_contributions` beside the existing file/cache rather than migrating the narrative into relational fragments;
- legacy Findings remain valid with no inferred contribution rows;
- new v2 Finding lineage can reference Threads/Resolutions now and Claims later; and
- existing citation, file-write, stale-recheck, and atomic cache semantics remain authoritative.

Alternatives to reject explicitly include making SQL the new canonical narrative, inferring lineage from Markdown/citations, or rewriting all legacy Finding files during migration.

No other ADR is required before M1. In particular, defer ADRs for generalized Artifact identity, generalized Anchor representation, Claim revision schema, Research Run/Job boundaries, frontend framework, model routing, vector search, graph storage, distributed workers, and external tool capability policy until the milestone that must implement them.

---

# Deliberate deferrals

M1 should explicitly **not** implement:

- generalized Artifact / Artifact Version / Representation tables;
- generalized non-PDF Anchor selectors;
- Claim or Claim-revision tables;
- Evidence Relationships;
- Coverage Snapshots;
- generalized Authority Decisions;
- Research Runs;
- Tool Invocation registry/receipts;
- browser automation or web archival;
- semantic/vector retrieval;
- graph database storage;
- automatic entity resolution;
- generalized OSINT connectors;
- a generic agent runtime or agent swarm;
- model routing infrastructure;
- distributed compute or GPU scheduling;
- worker capability registration;
- frontend-framework replacement;
- a universal event store;
- conversion of Corkboard edges into Claims;
- conversion of legacy Watches/Pulls into Threads;
- cleanup/remapping of current Finding statuses; or
- automatic semantic backfill of legacy data.

These are not rejected capabilities. They are deferred because the first useful Case does not require them.

---

# Implementation sequence from here

The M1 boundary is accepted in the two ADRs and
[`M1_INVESTIGATION_SPINE_IMPLEMENTATION_SPEC.md`](M1_INVESTIGATION_SPINE_IMPLEMENTATION_SPEC.md).
Implementation should proceed in the order fixed there:

1. add the single additive M1 migration and ORM records;
2. prove title-only/full-caller Case compatibility;
3. implement the focused investigation service and transaction tests;
4. add the HTTP, Librarian, and bounded MCP contracts;
5. add the minimal server-rendered Case/Thread experience;
6. pass the automated and live Federal Register acceptance gates; and
7. stop before M2.

Only after M1 is usable should `SYSTEM_ARCHITECTURE.md` be revised or created from the architecture that actually emerged. Re-evaluate M2 using the first Case experience and the Microsoft–Activision fixture before committing the Claim/Research Run schema.

`COMPATIBILITY_AND_MIGRATION_INVARIANTS.md` does not need to be a separate document yet; this roadmap is its canonical planning home until implementation complexity makes a separate contract clearer.

## Readiness verdict

Sourcery is ready to implement M1. The architecture decisions and implementation contract are complete; no implementation code was written during planning.

The first implementation is not an Artifact model, agent runtime, tool layer, graph, or infrastructure refactor.

It is the **Investigation Spine**: make a Case understandable, followable, resolvable, and traceable using the evidence system Sourcery already proved.
