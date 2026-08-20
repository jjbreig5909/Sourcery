# Foundation F0 Review

**Status:** Decision record — final foundation-design pass

**Date:** 2026-08-20

**Branch reviewed:** `reboot/investigative-system`

**Scope:** Product meaning, epistemic grammar, evidence and provenance, memory, autonomy, UX, compatibility, and reference-investigation fit. No implementation was performed.

## Executive conclusion

Sourcery's foundation is coherent and differentiated.

The product direction is no longer “a document engine plus an agent.” It is an evidence-centered investigative system whose user-facing grammar is deliberately small:

> **Case → Thread → Resolution and, when earned, Finding**

The existing document-first implementation remains a valuable evidence kernel. It already protects immutable acquisition, Page-level citation, selective OCR provenance, coverage, durable Jobs, Finding Markdown, and reviewed Corkboard relationships. The v2 foundation extends those behaviors rather than replacing them.

The largest remaining ambiguity was Evidence. Older Vision language treated Evidence both as source material and as a step in an investigative sequence. F0 resolves that:

> **Artifacts are preserved material. Evidence is the role an exact Anchor or prior Claim plays relative to a target Claim.**

The smallest robust internal grammar is now settled around Artifact, Anchor, Claim, Evidence Relationship, Coverage Snapshot, Research Run, Authority Decision, Resolution, and Finding. Observation and Source Assertion are Claim kinds. Hypothesis is an Analytic Claim under test. Lead is a product projection. Timeline and Corkboard are lenses, not competing truth stores.

No foundational contradiction now requires a rewrite, generalized ontology, agent swarm, graph database, distributed scheduler, or infrastructure selection.

## Canonical consistency review

### Case, Section, Thread, Resolution, and Finding

**Result: coherent after clarification.**

The canonical product documents agree that:

- Case is the root investigation and default policy and memory boundary.
- A new Case requires only a title.
- Section is optional organization without epistemic effect.
- Thread is any line of inquiry worth following.
- Threads may nest and cross-reference while sharing Case knowledge.
- Resolved and Dead Threads retain concise reasons.
- A Resolution answers one Thread.
- A Finding is an optional durable synthesis that may combine several Threads.

F0 adds the missing structural distinction between Resolution and Finding lineage:

- every Resolved Thread has an accepted Resolution;
- a Resolution can remain local and never become a Finding;
- a Finding retains explicit contribution links to Threads, Resolutions, and material Claims; and
- the evidence path remains `Finding → Claim → Evidence Relationship → Anchor → Artifact and provenance`.

A Finding is not a status promotion of a Resolution. They are different user-facing records with different scope.

### Artifact versus Evidence

**Conflict found and resolved.**

Older Vision language called court records, webpages, API responses, and other source material “evidence” before a Claim existed. It also placed Evidence in a sequence between Observation and Lead. That could have produced a generic `Evidence` table containing files, quotations, extractions, citations, and conclusions.

The reconciled foundation defines:

- Artifact as stable logical material;
- Artifact Version as a distinguishable release or state;
- Representation as one concrete encoding or derivation;
- Anchor as an exact selector into a Representation; and
- Evidence Relationship as the contextual role of an Anchor or prior Claim relative to a target Claim.

The investigative sequence remains useful product language, but it is explicitly not a database lifecycle.

### Claim and Hypothesis semantics

**Missing definition found and resolved.**

The prior canonical documents protected hypotheses and attribution but did not define a common durable proposition model.

F0 defines one Claim identity with immutable revisions and three minimum kinds:

1. Observation;
2. Source Assertion; and
3. Analytic Claim.

A Hypothesis is an Analytic Claim under test, not a separate truth-bearing class.

This is intentionally smaller than the Pro dossier's possible ontology. Assumptions and competing explanations can initially be Claims and typed Claim-to-Claim relationships. Specialized objects are deferred until behavior earns them.

### Thread hierarchy and cross-Thread knowledge

**Potential contradiction resolved.**

A hierarchical Thread UI could have implied isolated conversational memory or proof inheritance.

F0 makes hierarchy organizational and decompositional only. It does not imply truth, causation, or exclusive ownership. Artifacts, Claims, entities, Evidence Relationships, Research Runs, and prior failures may be associated with several Threads and retrieved throughout the authorized Case.

The Thread Current Read is a compact versioned assessment, not a private memory store.

### Waiting semantics

**Consistent direction, strengthened definition.**

`Waiting` now has one meaning: Sourcery requires a specific input, decision, access grant, material, or authorization from the user before useful work can continue.

Queued work, running work, temporary source failure, retryable tool failure, OCR backlog, uncertainty, and standing watches do not make a Thread Waiting.

Execution state belongs to Research Runs and Jobs. A Waiting item states what is needed, why, the consequence of declining, and Sourcery's recommendation where possible.

### Finding lineage

**Gap found and resolved at the domain level.**

The UX direction required visible lineage but did not settle the internal path.

F0 requires a Finding to preserve contributions from Threads, Resolutions, and material Claims. It remains traceable through Evidence Relationships to exact Anchors and provenance.

The exact associative schema is an implementation decision, but a monolithic Markdown narrative alone is no longer sufficient structured lineage. Existing canonical Finding Markdown remains the durable human-readable form and must not be discarded.

### Timeline semantics

**No material disagreement; terminology reinforced.**

Timeline represents chronology in the subject of the investigation.

Capture time, processing time, Research Runs, Jobs, searches, and agent activity belong to provenance or research history. Subject events use explicit event or valid time with precision and uncertainty. Acquisition order must never fill missing chronology.

### Research-memory boundaries

**Direction was sound; persistence boundaries clarified.**

Research Memory correctly distinguished durable memory from contextual recall but used “evidence” loosely in places.

F0 separates:

- the durable research ledger;
- durable and revisable Case knowledge;
- versioned Current Reads; and
- rebuildable derived recall such as indexes, embeddings, summaries, and layouts.

Past searches, failures, dead ends, contradictions, corrections, identity decisions, prior interpretations, tools, Coverage Snapshots, and stop reasons generally survive. Model context remains selective and disposable.

### Autonomy and escalation

**Direction was coherent; execution and authority clarified.**

The user remains escalation rather than default operator.

F0 introduces the Research Run as the durable record of bounded investigative work and distinguishes it from the existing Job execution envelope.

Agents and tools may autonomously search, preserve material, inspect, create Threads, propose Claims, seek contradiction, and draft Current Reads, Resolutions, or Findings within policy. Explicit Authority Decisions accept consequential interpretations and actions.

Detailed capability risk classes, credentials, egress, and sensitive-person policy remain required before broad live autonomy, but the foundational boundary is settled.

### Workflow state versus epistemic state

**Conflict found in the current implementation; resolved for v2.**

Current Finding statuses combine editorial, epistemic, and publication ideas. Corkboard edge states also mix visual and epistemic vocabulary specialized to that workbench.

F0 separates:

1. Thread condition;
2. execution state;
3. authority/workflow state;
4. epistemic assessment; and
5. publication/disclosure state.

Existing values remain compatibility vocabularies. They are not silently reinterpreted as universal v2 enums.

### Source attribution

**Missing common rule resolved.**

F0 distinguishes:

- what an Artifact visibly contains;
- what a source asserts;
- what a tool extracted or classified;
- what Sourcery or the investigator analytically assesses; and
- what has been accepted as a durable conclusion.

Attribution survives summarization. Official status is provenance, not automatic truth.

### Contradiction and limiting evidence

**Existing strong behavior generalized.**

Current Corkboard evidence roles already preserve supporting, contradicting, and limiting Page excerpts. Finding counterevidence is currently less rigorous because it can remain unanchored prose.

F0 generalizes one Evidence Relationship model with supporting, contradicting, limiting, and contextual roles. Contradiction may coexist with support and may remain unresolved.

Current counterevidence prose remains historical content; future consequential counterevidence should gain exact Anchors and relationships.

### Coverage

**Existing strength preserved and generalized.**

Current Page coverage already distinguishes searchable, pending, quarantined, failed, blank, and unclassified states.

F0 defines immutable Coverage Snapshots for a search, Research Run, Resolution, Finding, or absence Claim. They preserve the actual Collections, dates, processed scope, queries, aliases, failures, excluded material, unavailable tools, and capture time under which the assessment was made.

Current Case coverage remains a live projection. It does not retroactively replace the scope of an older conclusion.

### User-facing simplicity versus internal rigor

**No contradiction. This is the central design pattern.**

The user sees Cases, Threads, Resolutions, Findings, concise confidence reasons, meaningful contradiction, and direct evidence access.

Internally, Sourcery preserves Claims, revisions, Anchors, Evidence Relationships, Coverage Snapshots, Research Runs, authority, source ancestry, and identity decisions.

The internal model is justified because it lets Sourcery perform epistemic paperwork automatically. It must not leak into forms and workflow ceremony unless the user needs it to judge a consequential conclusion.

## Smallest robust internal model

| Concept | Durable representation | Why it earns a place |
| --- | --- | --- |
| **Case** | First-class | Root policy, memory, sensitivity, and investigation boundary. |
| **Section** | First-class lightweight organizer | Supports human organization without epistemic semantics. |
| **Thread** | First-class | User-facing inquiry, shared-memory viewpoint, state, Current Read, and lineage. |
| **Resolution** | First-class | Required bounded answer and stop record for a Resolved Thread. |
| **Finding** | First-class plus canonical Markdown | Durable multi-Thread conclusion and reusable synthesis. |
| **Source / Collection** | First-class | Preserves origin, methodology, coverage, rights, and dependency. |
| **Capture / Acquisition** | First-class receipt | Preserves successful and failed acquisition history. |
| **Asset** | First-class immutable bytes | Protects exact content identity and deduplication. |
| **Artifact** | First-class logical material | Separates investigative identity from byte identity and Case interpretation. |
| **Artifact Version** | First-class | Preserves revisions, releases, corrections, and redaction genealogy. |
| **Representation** | First-class or typed durable record | Distinguishes source encodings from OCR, renderings, transcripts, and normalized data. |
| **Anchor** | First-class exact selector | Makes claims verifiable across PDFs, HTML, data, images, and media. |
| **Claim + revision** | First-class | Common proposition identity for attribution, testing, contradiction, reuse, and correction. |
| **Observation** | Claim kind | Needs Claim behavior without a separate storage universe. |
| **Source Assertion** | Claim kind | Keeps accurate attribution separate from truth acceptance. |
| **Analytic Claim** | Claim kind | Represents Sourcery or investigator judgment explicitly. |
| **Hypothesis** | Analytic Claim posture | Cheap to create; no duplicate truth-bearing class needed. |
| **Evidence Relationship** | First-class | Records how exact material supports, contradicts, limits, or contextualizes a Claim. |
| **Coverage Snapshot** | First-class immutable receipt | Qualifies absence and completeness at the time of assessment. |
| **Research Run** | First-class | Makes autonomous research bounded, durable, resumable, and inspectable. |
| **Tool Invocation / search attempt / stop decision** | Durable supporting records in the research ledger | Necessary provenance and memory without user-facing object proliferation. |
| **Authority Decision** | First-class or shared decision ledger | Prevents autonomous proposals from silently becoming accepted knowledge. |
| **Current Read revision** | Durable compact assessment | Gives each Thread useful present memory without erasing history. |
| **Entity / Mention / Identity Decision** | Durable supporting grammar | Prevents destructive alias and person matching in every reference Case. |
| **Lead** | Projection or label | Underlying Artifact, Claim, relationship, or proposed Thread already carries durable meaning. |
| **Question** | Usually Thread purpose | A separate object is unnecessary until independent question behavior is demonstrated. |
| **Competing explanation set** | Typed Claim relationships initially | Avoids an ontology object before a concrete workflow requires one. |
| **Graph edge** | Projection of a relationship Claim or speculative Corkboard connection | Prevents visual lines from becoming facts. |
| **Timeline item** | Projection of subject-time Claims and Anchors | Keeps subject chronology separate from execution history. |

## Compatibility invariants

Roadmap and implementation planning must preserve:

- existing Capture receipts, including failures;
- SHA-256 Asset identity, atomic publication, and read-only raw bytes;
- Document, Page, Passage, and ProcessingRun identifiers and meanings;
- source Page labels, Page ownership, Lightbox routes, and exact citation behavior;
- native/OCR distinction, quality states, quarantine, and processing receipts;
- complete Page coverage reconciliation;
- Finding Markdown as durable human-readable canonical content and the atomic DB cache pattern;
- Finding citations and recheck history;
- Corkboard cards, hypotheses, exact Page evidence excerpts, evidence roles, proposal and decision history, optimistic versioning, and stale-proposal behavior;
- Job leases, retries, priorities, idempotency, and terminal receipts;
- Thread Pulls, Thread Watches, watch runs, feeds, collection proposals, and their history;
- conservative entity concept, alias, and document-genealogy behavior; and
- current regression tests as preserved contracts unless an explicit compatibility decision replaces them with equivalent or stronger tests.

Future generalized records wrap, reference, or project these structures. They do not rename or repurpose existing identifiers to make a cleaner greenfield schema.

## Current implementation conflicts carried into planning

These are implementation gaps, not unresolved F0 meanings:

1. Current Case creation requires purpose and research-question fields, while the canonical UX requires title-only creation.
2. No first-class Section, Thread, Current Read, Resolution, Claim, Evidence Relationship, Research Run, Coverage Snapshot, or Authority Decision exists.
3. Current `Document` is a valuable PDF specialization, not the universal Artifact.
4. Current ProcessingRun targets Document/Page only.
5. Finding statuses mix workflow, epistemic, and publication dimensions.
6. Initial Findings may be created directly at consequential statuses, unlike Corkboard's stronger proposal/decision boundary.
7. Finding counterevidence may be unanchored prose.
8. Finding Markdown does not yet have structured multi-Thread lineage.
9. Corkboard edges are specialized visual relationships, not universal relationship Claims.
10. `ThreadPull` and `ThreadWatch` are legacy edge-scoped concepts whose names can be confused with new first-class Threads.
11. Current source and entity identity are substantially Case-local even though immutable material and some identities may be shared.
12. No generalized Tool Invocation, capability policy, web capture, or live OSINT receipt exists.

The roadmap should address these additively and in a sequence that keeps the Federal Register regression Case green.

## Reference-investigation verification

### Federal Register

The model preserves current Captures, immutable Assets, exact Pages, OCR Representations, coverage categories, Finding Markdown, Watches, Jobs, and Corkboard review. Artifact and Anchor records can wrap the PDF specialization without changing citations.

**Weakness exposed:** compatibility mappings and regression invariants must exist before any generalized schema migration.

### JFK Records Collection

Artifact Versions and Representations handle multiple releases, scans, and redaction changes. Anchors handle pages and image regions. Source ancestry handles copies. Mentions and reversible Identity Decisions handle aliases. Shared Case memory lets old evidence gain new meaning.

**Weakness exposed:** identity decision and version-genealogy behavior cannot be deferred indefinitely if JFK is an early milestone.

### Boeing 737 MAX / MCAS

Source Assertions remain attributed; Analytic Claims carry technical inference. Time, jurisdiction, capacity, and configuration qualifiers prevent false contradiction. Competing Claims and Evidence Relationships support alternative explanations. Findings synthesize several Thread Resolutions.

**Weakness exposed:** the Claim and evidence bridge must precede ambitious autonomous synthesis; Markdown alone is insufficient.

### Microsoft–Activision

Title-only Case creation, bounded orientation, restrained Threads, structured records, jurisdictional Claims, subject Timeline, and clean Resolutions fit without special architecture.

**Weakness exposed:** the product needs an actual Case Brief and Thread spine early enough to validate simple interaction before building broad OSINT machinery.

### Epstein Files

Mentions remain distinct from identity and wrongdoing. Allegations remain Source Assertions. Limiting evidence can explicitly say what association does not establish. Source ancestry prevents repeated reporting from becoming fake corroboration. Sensitive scope and consequential conclusions require authority.

**Weakness exposed:** permission, safety, retention, and publication controls are prerequisites for this fixture, but not reasons to complicate the universal epistemic model.

## F0 exit criteria

Foundation F0 is complete when:

- [x] The Product Constitution and Vision agree on the product thesis and simple interaction principle.
- [x] Case, Section, Thread, Resolution, and Finding have non-overlapping definitions.
- [x] Thread hierarchy and cross-Thread knowledge behavior are explicit.
- [x] Waiting has one strict user-facing meaning.
- [x] Timeline means subject chronology, not execution history.
- [x] Artifact, Version, Representation, Anchor, Claim, Evidence Relationship, Coverage Snapshot, Research Run, and Authority Decision have justified boundaries.
- [x] Observation and Source Assertion are distinct from analytic judgment.
- [x] Hypothesis is cheap, revisable, and impossible to mistake for accepted evidence.
- [x] Evidence is defined as a role relative to a Claim rather than a lifecycle object.
- [x] Support, contradiction, limitation, and context can coexist.
- [x] Confidence dimensions remain separate and no universal score is required.
- [x] Source attribution, ancestry, independence, temporal scope, coverage, correction, and supersession are defined.
- [x] Resolution and Finding lineage is explicit.
- [x] Durable memory is separated from contextual recall and model context.
- [x] Research Run is distinct from Job and autonomy is bounded, resumable, and authority-aware.
- [x] Existing evidence, citation, coverage, Finding, Corkboard, Job, Watch, and test behavior is protected by explicit compatibility invariants.
- [x] The reference investigations fit one general foundation without special-case core architecture.
- [x] Remaining disagreements are implementation sequence or detailed policy questions, not unresolved meanings.
- [ ] The reconciled canonical files are committed to the branch and their status/order is visible in the Documentation Map.
- [ ] The next phase converts these meanings into a roadmap, additive migration plan, API slices, compatibility tests, and only then implementation.

## Verdict

# F0 READY WITH MINOR CLEANUP

The foundation is ready for roadmap and implementation planning once the reconciled documents are committed.

The remaining unchecked items are administrative and phase-transition work, not semantic blockers. F0 does not need a universal ontology, detailed schema, generalized agent runtime, complete permission matrix, or infrastructure selection.

Before broad live OSINT autonomy or the Epstein fixture, Sourcery will still need detailed action/permission, security, safety, retention, and tool-integration contracts. Those are capability prerequisites, not reasons to keep debating what a Case, Thread, Evidence Relationship, or Finding means.

## Immediate next step

The next fresh task should produce `ROADMAP.md` and the implementation-planning spine without writing code.

It should:

1. read the canonical documents in their new order;
2. derive a small sequence of v2 vertical milestones from the reference investigations;
3. choose the first additive schema and API slice;
4. specify compatibility invariants and regression gates for each milestone;
5. identify which current tables and services are preserved, wrapped, extended, or eventually deprecated;
6. separate product milestones from infrastructure enablers;
7. create only the ADRs required by real consequential choices;
8. define explicit deferrals and non-goals; and
9. stop before implementation.

The strongest likely first vertical slice is the **investigation spine**: title-only compatible Case creation, Sections, first-class Threads, Thread relations, Current Read revisions, Resolutions, Finding contribution lineage, and a minimal Case Brief projection—using the existing Page evidence and Finding kernel rather than waiting for generalized multi-format ingestion.

The roadmap should evaluate that candidate rather than accept it blindly. The goal is to make one real existing Case feel like Sourcery v2 while keeping every current citation and provenance guarantee intact.

### Suggested fresh-task prompt

> Conduct Sourcery v2 roadmap and implementation planning on `reboot/investigative-system`. Read the canonical F0 documents in `docs/DOCUMENTATION_MAP.md` order and treat `docs/FOUNDATION_F0_REVIEW.md` as the exit decision. Do not implement code. Create `docs/ROADMAP.md`, define reference-investigation milestone gates, identify the first additive schema/API vertical slice, state compatibility and migration invariants, map current modules and tables to keep/extend/wrap/defer, and propose only the ADRs required before that first slice. Prefer evolutionary refactoring, conventional infrastructure, and one usable end-to-end Case experience over horizontal platform scaffolding.
