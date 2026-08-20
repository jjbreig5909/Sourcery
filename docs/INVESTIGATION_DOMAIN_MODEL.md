# Investigation Domain Model

**Status:** Canonical — Foundation F0

Sourcery models an investigation as a living body of preserved material, questions, claims, research history, and revisable conclusions. It is not a task board, a graph database wearing a trench coat, or a universal ontology.

The model exists to make the simple Case → Thread → Resolution/Finding experience trustworthy. Every durable concept must earn its place by preserving provenance, uncertainty, contradiction, lineage, memory, or resumable work.

## Product grammar

### Case

A **Case** is the root investigation and the default policy, memory, and collaboration boundary.

A Case requires only a stable identity and title. It may also contain a purpose, question, hunch, URLs, files, datasets, archives, source policy, sensitivity profile, or other starting material.

A Case owns its interpretation and research history. Preserved material may be reused across Cases without duplicating immutable bytes, but every Case association and any cross-Case knowledge use must remain explicit and policy-authorized.

### Section

A **Section** is optional, non-epistemic organization inside a Case.

Sections group Threads for human orientation. They do not change truth, evidence, retrieval scope, authority, or research behavior. They should be cheap to create, move, rename, and ignore.

### Thread

A **Thread** is Sourcery's core user-facing unit of inquiry: any question, hunch, discrepancy, relationship, unusual source, recurring name, contradiction, or vague “hmm” worth following.

A Thread begins in natural language and maintains:

- its original inquiry;
- a concise, versioned **Current Read**;
- material claims, evidence, contradictions, and limitations;
- useful next work;
- its research history; and
- relationships to other Threads, Resolutions, and Findings.

Threads may nest to arbitrary useful depth. Parent/child structure expresses decomposition or organization, not proof or causation. Threads may also cross-reference any other Thread through a typed relationship.

Every Thread belongs to one Case, but Thread memory is not isolated. Claims, artifacts, entities, events, prior failures, and other Case knowledge may be relevant across the Case.

### Thread state

Thread state describes who can productively move the inquiry next. It is not a job status, progress bar, or measure of certainty.

| State | Meaning |
| --- | --- |
| **Active** | Sourcery owns a useful next move, including bounded standing or passive work. The Thread may be researching, queued, retrying, or watching for new material. |
| **Waiting** | Useful progress requires a specific decision, authorization, access, clarification, source, or other input from the user. |
| **Resolved** | An accepted Resolution gives the Thread a supportable bounded answer. |
| **Dead** | The line is not worth pursuing under the present evidence, scope, or question, and an accepted concise reason records why. |

`Waiting` is deliberately narrow. It must not mean “work is running,” “the queue is busy,” “the answer is uncertain,” “a tool failed,” or “Sourcery has not tried enough.”

A Dead Thread retains its full history and may be reopened when new material, corrected identity, changed scope, or a better formulation genuinely warrants it.

Operational execution states such as queued, running, retrying, failed, completed, paused, or watching belong to Research Runs and Jobs, not to Thread state.

### Resolution

Every Resolved Thread has a durable **Resolution**.

A Resolution is a concise, traceable statement of:

- what the Thread established or bounded;
- what remains uncertain;
- the material claims and evidence relationships on which it relies;
- relevant contradictory or limiting evidence;
- the applicable coverage snapshot; and
- why further work was stopped.

A Resolution is not automatically a Finding. Reopening a Thread does not erase its prior Resolution; a later Resolution supersedes it with an explicit reason.

Sourcery may draft or propose a Resolution. Acceptance follows the Case's authority policy. In ordinary consequential investigative work, the user approves the conclusion rather than completing supporting epistemic paperwork.

### Finding

A **Finding** is an optional durable conclusion or synthesis worth preserving beyond one Thread.

A Finding may combine multiple Threads, branches, Resolutions, and Claims. It must preserve visible lineage to the Threads that contributed to it and remain traceable through Claims and Evidence Relationships to exact source Anchors.

Findings are revisable and may be proposed, accepted, corrected, superseded, withdrawn, or published. Publication is a separate decision from whether a Finding is accepted for internal investigative use.

Existing canonical Finding Markdown remains a durable human-readable representation. Structured lineage and evidence links augment it; they do not replace or silently rewrite it.

## Smallest robust internal epistemic grammar

The product grammar stays simple because Sourcery carries a small amount of additional rigor internally.

### Preserved material

The preservation layer is defined in `EVIDENCE_AND_PROVENANCE.md`. Its core concepts are:

- **Source / Collection** — who or what made material available and the scope or methodology of that body of material;
- **Capture / Acquisition** — one attempt to retrieve or receive material;
- **Artifact** — the stable identity of an investigative item;
- **Artifact Version** — one distinguishable state, release, or edition of that item;
- **Representation** — one concrete encoding or rendering of a version, backed by immutable content when available; and
- **Anchor** — an exact, media-aware selector into a particular representation.

An Artifact is material, not a conclusion. An Asset hash identifies bytes, not the full logical identity or meaning of an Artifact.

### Claim

A **Claim** is a durable proposition Sourcery needs to attribute, test, compare, cite, or reuse.

A Claim has a stable identity and immutable revisions. A revision records its wording, qualifiers, attribution, time scope, jurisdiction or other relevant scope, author or producing process, and supersession relationship.

The minimum Claim kinds are:

| Kind | Meaning |
| --- | --- |
| **Observation** | A low-interpretation record of what was encountered, extracted, measured, or visibly present. |
| **Source assertion** | An attributed statement that a source, person, organization, record, or tool asserts something. Accurate capture of the assertion does not establish that the assertion is true. |
| **Analytic claim** | An assessment made by Sourcery or the investigator from one or more observations, assertions, or other Claims. |

A **Hypothesis** is an analytic Claim explicitly under test. It is a posture and purpose, not a separate truth-bearing class. The same Claim may move from unassessed hypothesis to supported, contested, or not supported without losing its identity or history.

Relationships and events are structured shapes of Claims, not automatically true graph edges or separate sources of truth. A relationship Claim can carry subject, predicate, object, capacity, time, and scope qualifiers. An event Claim can carry participants and event or valid time. Corkboard and Timeline are projections over these records.

### Evidence Relationship

An **Evidence Relationship** explains how a specific Anchor or Claim revision bears on a target Claim revision.

Its minimum roles are:

- **supporting**;
- **contradicting**;
- **limiting**; and
- **contextual**.

The relationship records a concise rationale, directness, attribution path, relevant temporal or jurisdictional scope, source-ancestry or dependency concerns, authoring actor or process, and authority state.

Evidence is therefore a role in a relationship, not a lifecycle stage or generic object bucket. The same Anchor or assertion may play different roles relative to different Claims.

### Coverage Snapshot

A **Coverage Snapshot** is an immutable record of the material and capabilities actually available for a particular search, Research Run, Resolution, or Finding.

It records enough scope to qualify absence and completeness: included Collections, time range, processed and searchable units, exclusions, failures, unavailable tools, relevant queries or aliases, and capture time.

Coverage is not a mutable percentage attached to a conclusion forever. Conclusions that depend on absence or corpus completeness retain the snapshot under which they were made.

### Research Run

A **Research Run** is the durable record of one bounded attempt to advance a Case or Thread.

It records the objective, scope, plan and revisions, allowed capabilities, budgets, steps, tool invocations, checkpoints, results, failures, coverage, stop reason, and outcome.

A Research Run is not a Job. A Job is an execution envelope used to perform mechanical or model work. One Research Run may create many Jobs, and many Jobs—such as routine OCR—may exist without a Research Run.

Tool invocations, search attempts, plan revisions, and stop decisions are supporting durable records within the research ledger. They do not each require a new user-facing object.

### Authority Decision

An **Authority Decision** records when a proposed consequential interpretation or change is accepted, edited, rejected, superseded, or withdrawn, and by whom or what policy.

This generalizes the strongest behavior already present in Corkboard edge review. Low-risk deterministic derivations may be accepted automatically by explicit policy. Consequential analytic conclusions normally require the user.

### Current Read and research ledger

The **research ledger** is the append-oriented history of meaningful actions and decisions across the Case.

A Thread's **Current Read** is a compact, versioned assessment derived from Case knowledge and recent work. It remains linked to the Claims, Evidence Relationships, Coverage Snapshots, Research Runs, and prior Current Reads that informed it.

The ledger and prior Current Reads are durable. Briefs, search indexes, graph layouts, embeddings, and relevance rankings are projections with the rebuildability guarantees defined in `RESEARCH_MEMORY.md`.

## Supporting identity grammar

Investigations repeatedly depend on deciding whether two names or records refer to the same thing. The minimum durable identity support is:

- **Entity / Referent** — the investigator's current stable identity for a person, organization, place, identifier, or other recurring subject;
- **Mention** — an anchored occurrence or source-level reference, not an automatic identity match; and
- **Identity Decision** — a positive, negative, uncertain, split, or reversed resolution with rationale, evidence, author/process, and history.

Source records and prior decisions are never destroyed by a merge. Entity resolution may later receive a dedicated design document, but these invariants are part of the foundation because the reference investigations cannot be handled safely without them.

## Concepts intentionally not promoted into separate top-level objects

The foundation avoids extra ontology unless behavior requires it.

- A **Question** is normally the natural-language purpose of a Thread.
- A **Lead** is a promising Observation, Claim, Artifact, relationship, or proposed Thread surfaced for attention. Its underlying record and proposal are durable; “Lead” is a product label or projection.
- An **Observation** and **Source Assertion** are Claim kinds, not separate storage universes.
- A **Hypothesis** is an analytic Claim under test.
- A **Competing explanation set** is initially represented by typed Claim-to-Claim relationships such as `alternative_to`, `competes_with`, or `incompatible_with`.
- A **Tool result** is preserved as an Artifact/Representation or invocation output and may generate proposed Claims. It is not accepted knowledge by itself.
- A **graph edge** is a view of a relationship Claim or an explicitly speculative Corkboard connection, never an independent fact.
- A **timeline item** is a view of subject-time Claims and anchored source material, never a research-execution event.

These concepts may gain specialized records later only when concrete behavior, integrity, or performance requires them.

## Separate state dimensions

Sourcery must not overload one status field with unrelated meanings.

1. **Thread condition:** Active, Waiting, Resolved, Dead.
2. **Execution state:** queued, running, retrying, paused, failed, completed, watching, or equivalent.
3. **Authority/workflow state:** proposed, accepted, rejected, superseded, withdrawn, or equivalent.
4. **Epistemic assessment:** unassessed, under test, supported, contested, not supported, or indeterminate, always with reasons and coverage.
5. **Publication/disclosure state:** private, shareable, exported, published, corrected, withdrawn, or equivalent.

The exact implementation vocabulary may be refined through ADRs, but these dimensions must remain separate.

Existing Corkboard edge statuses and Finding statuses are compatibility vocabularies, not the universal v2 state model. They must not be silently reinterpreted.

## Authority and revision

Agents, tools, and deterministic processors may create Observations, Source Assertions, candidate Claims, proposed Evidence Relationships, Current Reads, and proposed Resolutions or Findings within policy.

Acceptance authority is explicit and consequence-proportional. Low-risk deterministic derivations may be accepted by policy. Consequential analytic conclusions normally require the user.

Corrections never rewrite history into a falsely seamless story:

- Claims gain new revisions or explicit supersession;
- Evidence Relationships may be challenged or superseded;
- Resolutions and Findings preserve prior versions;
- dependent conclusions can be identified for recheck; and
- rejected proposals and Dead Threads remain discoverable.

## Cross-Thread and cross-Case knowledge

Artifacts, Claims, entities, dates, source ancestry, and other Case knowledge are associated with Threads rather than exclusively owned by one Thread.

Every durable item records its origin and relevant Thread associations. Retrieval may bring an item into another Thread when it materially helps, including old evidence that acquires new meaning.

Cross-Case retrieval is allowed only when authorized and must identify the additional Case or globally preserved material used. A shared Artifact does not imply shared interpretation, policy, or accepted Claims.

## Compatibility with the existing evidence kernel

The v2 model extends the existing implementation additively.

- Current `Capture` records remain acquisition receipts.
- Current SHA-256 `Asset` records and read-only raw bytes remain immutable content objects.
- Current `Document`, `Page`, and `Passage` records remain the authoritative PDF specialization and exact citation path.
- Existing Page identifiers, source labels, Lightbox links, OCR states, and processing receipts remain valid.
- Current Finding Markdown and its atomic database cache remain valid human-readable records.
- Current Corkboard proposals, exact Page excerpts, evidence roles, decisions, and stale-version behavior remain preserved.
- Current Jobs, Thread Pulls, Thread Watches, watch runs, feeds, collection proposals, and their idempotency receipts remain historical truth.

Future Artifact, Anchor, Claim, Evidence Relationship, Resolution, Research Run, Coverage Snapshot, and Authority Decision records wrap or reference these structures. They do not rename, repurpose, or delete the identifiers that existing citations and tests rely on.

The existing names `ThreadPull` and `ThreadWatch` describe legacy edge-scoped research receipts. They must not be mistaken for the new first-class Thread object; compatibility names may remain while new APIs make the distinction explicit.

## Core invariants

- Raw acquired bytes are immutable; corrections create new Captures, versions, representations, or annotations.
- Every consequential derived statement traces to exact source Anchors, prior Claims, tool or processing provenance, or explicit human input.
- Source Assertions remain distinct from analytic Claims.
- Evidence role is relative to a Claim.
- Supporting and contradictory evidence may coexist.
- Absence and completeness Claims retain a Coverage Snapshot.
- Thread hierarchy never isolates Case knowledge or implies proof.
- Accepted knowledge changes through a recorded Authority Decision or explicit policy, never silent overwrite.
- Resolutions and Findings preserve Thread lineage and underlying evidence.
- Entity resolution and source genealogy remain non-destructive and reversible.
- Derived indexes, embeddings, summaries, and layouts never become the sole record of what Sourcery knows.
