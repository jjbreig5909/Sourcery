# Sourcery Documentation Map

**Status:** Canonical project index

## Purpose

This document identifies the documentation Sourcery has or may require as the product develops.

It is a map, not a mandate to create every imaginable document.

Create documentation when it settles a consequential meaning or decision, preserves implementation truth, coordinates work, or prevents the project from repeatedly reopening the same question. Consolidate related topics when that produces a clearer project.

The repository is the canonical shared memory between product work, research, implementation, and future agents.

## Canonical reading order

When the documents exist, read them in this order:

1. `docs/PRODUCT_CONSTITUTION.md`
2. `docs/VISION.md`
3. `docs/INVESTIGATION_DOMAIN_MODEL.md`
4. `docs/EVIDENCE_AND_PROVENANCE.md`
5. `docs/CLAIMS_CONFIDENCE_AND_CONTRADICTION.md`
6. `docs/UX_AND_INFORMATION_ARCHITECTURE.md`
7. `docs/RESEARCH_MEMORY.md`
8. `docs/AUTONOMOUS_RESEARCH_ARCHITECTURE.md`
9. `docs/REFERENCE_INVESTIGATIONS.md`
10. relevant Architecture Decision Records
11. `docs/CURRENT_STATE.md`
12. `docs/DOCUMENTATION_MAP.md`
13. `docs/Sourcery_Pro_Dossier.md`
14. `sourcery-final-prd.md` as historical context only
15. the actual code and tests as implementation truth

`docs/FOUNDATION_F0_REVIEW.md` records the F0 reconciliation and exit decision. It is a decision snapshot, not a document that outranks the canonical design it reviewed.

Newer canonical documents supersede older design assumptions. Conflicts must be surfaced and resolved explicitly rather than silently blended.

## Document status vocabulary

Use a small status vocabulary:

- **Canonical** — controls the product or architecture topic until superseded.
- **Current-state** — describes implementation truth at a stated revision or date and must be refreshed as the code changes.
- **Decision record** — records a bounded decision, rationale, alternatives, and consequences.
- **Supporting research** — informs decisions but is not canonical law.
- **Historical** — retained for context and provenance; does not control current design.
- **Proposed** — a draft not yet accepted as canonical.

Canonical status does not mean immutable forever. It means changes should be deliberate and conflicts should be visible.

## Foundation F0 — meaning of the product

These documents settle what Sourcery means before roadmap and implementation planning.

### `PRODUCT_CONSTITUTION.md`

Defines durable product, investigative, UX, autonomy, and engineering principles.

**Status:** Canonical.

### `VISION.md`

Defines the problem, product thesis, intended experience, long-term capabilities, and what Sourcery is not.

It describes the flow of investigation without turning Evidence into a lifecycle object.

**Status:** Canonical.

### `INVESTIGATION_DOMAIN_MODEL.md`

Defines the user-facing Case → Thread → Resolution/Finding grammar and the smallest robust internal model needed to make it trustworthy.

It also defines which concepts are first-class, typed Claims, supporting structures, or projections.

**Status:** Canonical.

### `EVIDENCE_AND_PROVENANCE.md`

Defines Artifact identity, immutable acquisition, Versions, Representations, exact media-aware Anchors, provenance, processing and tool lineage, time, source ancestry, Coverage Snapshots, Evidence Relationships, and compatibility with the existing PDF/Page kernel.

**Status:** Canonical.

### `CLAIMS_CONFIDENCE_AND_CONTRADICTION.md`

Defines Observations, Source Assertions, Analytic Claims, hypotheses, attribution, support, contradiction, limitation, context, uncertainty, source quality, directness, independence, analytic confidence, coverage, competing explanations, and correction.

**Status:** Canonical.

### `UX_AND_INFORMATION_ARCHITECTURE.md`

Defines the Case Brief, primary Case lenses, Thread experience, progressive disclosure, Finding lineage, Timeline semantics, and the role of Corkboard and evidence inspection.

**Status:** Canonical.

### `RESEARCH_MEMORY.md`

Defines the durable research ledger, Case knowledge, Current Reads, contextual recall, cross-Thread and cross-Case memory, correction history, and derived projections.

**Status:** Canonical.

### `AUTONOMOUS_RESEARCH_ARCHITECTURE.md`

Defines the tractor principle, Research Runs, bounded autonomy, Research Run versus Job, stopping, Waiting, escalation, authority, passive work, shared memory, resilience, and least-agent behavior.

**Status:** Canonical at the foundation level. Detailed action permissions and tool security remain implementation-adjacent documents.

### `REFERENCE_INVESTIGATIONS.md`

Defines the Federal Register, JFK, Boeing 737 MAX / MCAS, Microsoft–Activision, and Epstein Cases as architectural, product, epistemic, safety, and compatibility stress tests.

**Status:** Canonical portfolio; fixture details evolve as capabilities and failures emerge.

### `FOUNDATION_F0_REVIEW.md`

Records the canonical consistency review, resolved ambiguities, compatibility constraints, reference-case validation, exit criteria, F0 verdict, and next phase.

**Status:** Decision record.

## Implementation truth and supporting context

### `CURRENT_STATE.md`

Describes the implementation that actually exists and evaluates its alignment with the canonical product direction.

It must distinguish implemented behavior from planned behavior and identify the branch, revision, and validation basis where practical.

**Status:** Current-state; periodically refresh.

### `DOCUMENTATION_MAP.md`

Defines project documentation, precedence, status, and creation rules.

**Status:** Canonical project index.

### `Sourcery_Pro_Dossier.md`

Provides independent research, critique, prior art, and recommendations that informed F0.

It is not canonical law. Accepted decisions are restated in canonical documents.

**Status:** Supporting research.

### `sourcery-final-prd.md`

Preserves the original document-first product design and implemented milestone context.

Its proven evidence-kernel ideas remain valuable, but its agent-first, Findings-only memory, two-screen UX, and instruction-enforced rigor assumptions are superseded where newer canonical documents conflict.

**Status:** Historical.

## Next phase — roadmap and implementation architecture

These documents should be created or revised before structural implementation begins.

### `ROADMAP.md`

Defines the currently justified v2 delivery sequence, milestone gates, reference-investigation validation, and deliberate deferrals.

It should not predict the entire future product or reproduce the historical PRD's milestone plan without re-deriving it.

**Status:** Proposed roadmap; the M1 implementation contract is accepted.

### `M1_INVESTIGATION_SPINE_IMPLEMENTATION_SPEC.md`

Defines the accepted implementation-adjacent contract for M1: exact additive tables and constraints, Case compatibility, Thread/Resolution/Finding-lineage transactions, HTTP and MCP boundaries, service ownership, migration/backfill policy, compatibility tests, and the Federal Register end-to-end gate.

It is intentionally limited to M1 and is controlled by the canonical F0 documents plus `ADR-0001` and `ADR-0002`.

**Status:** Accepted implementation contract for M1.

### `SYSTEM_ARCHITECTURE.md`

Defines major modules and boundaries, authoritative state, storage, APIs, workers, tool providers, projections, deployment topology, and evolutionary mapping from the current implementation.

**Status:** Revise during roadmap and implementation planning, after initial additive slices are understood.

### `COMPATIBILITY_AND_MIGRATION_INVARIANTS.md`

May be a standalone document or a focused section of `ROADMAP.md` and `SYSTEM_ARCHITECTURE.md`.

It records the current identifiers, routes, receipts, files, database behavior, APIs, and tests that v2 must preserve while adding new concepts.

**Status:** Required before the first schema migration. Avoid a separate document if an existing canonical home is clearer.

### Architecture Decision Records

Use short ADRs for consequential choices after alternatives are examined.

Likely early ADR topics include:

- Artifact identity and Case association around the existing Document/Page model;
- structured Finding lineage while retaining canonical Markdown and atomic DB caching;
- Claim revision and authority-decision persistence;
- Research Run, Job, and research-ledger boundaries;
- generalized Anchor representation and compatibility; and
- application-shell evolution around existing Lightbox and Corkboard.

Do not prewrite ADRs as rationalizations for an implementation choice that has not been evaluated.

## Core design required before its capability

Create or finalize these documents when implementation approaches the relevant capability.

### `INVESTIGATION_METHODOLOGY.md`

Defines the research behavior Sourcery should encourage or automate, informed by OSINT, investigative journalism, intelligence analysis, source criticism, scientific falsification, and correction practice.

**Status:** Required before substantial autonomous analytic work. F0 has settled the durable objects and invariants it will act upon.

### `AGENT_ACTION_AND_PERMISSION_MODEL.md`

Defines capabilities, risk classes, approval thresholds, budgets, credentials, data release, sensitive-person behavior, destructive actions, communication, publication, and policy decisions.

**Status:** Required before broad live OSINT autonomy or privileged tools. Not a blocker to roadmap planning or low-risk local prototype work.

### `TOOL_AND_MCP_INTEGRATION.md`

Defines the trusted capability registry, typed inputs and outputs, invocation receipts, provider trust, least-privilege credentials, network policy, data-release policy, raw-output preservation, and MCP's role as transport rather than authority.

**Status:** Required before generalized external-tool invocation.

### `ARTIFACT_AND_INGESTION_ARCHITECTURE.md`

Defines implementation contracts for documents, webpages, API records, structured datasets, images, audio/video, archives, email, manual material, and tool outputs using the canonical Artifact model.

**Status:** Create before the first non-PDF ingestion milestone.

### `WEB_CAPTURE_AND_ARCHIVAL.md`

Defines webpage preservation profiles, snapshots, request and response records, DOM and screenshots, WARC/WACZ where justified, selector stability, historical versions, quality review, and disappearing sources.

**Status:** Create before broad browser acquisition.

### `ENTITY_RESOLUTION_AND_GRAPH.md`

Defines Mentions, candidate matches, positive/negative/uncertain decisions, clusters, aliases, splits, reversal, provenance, temporal identity, relationship Claims, and graph projections.

**Status:** Create before generalized entity resolution or graph expansion becomes difficult to change.

### `SEARCH_AND_RETRIEVAL.md`

Defines lexical, exact, fuzzy, semantic, metadata, entity, temporal, graph, duplicate-aware, and context-expansion retrieval plus evaluation.

**Status:** Create when v2 retrieval behavior extends beyond current Page search or when a measured problem requires a new projection.

### `RESEARCH_PLANNING_AND_STOPPING.md`

Refines decomposition, effort allocation, diminishing returns, source-class expectations, stopping, standing work, and evaluation beyond the foundation's Research Run contract.

**Status:** Create before broad autonomous research planning.

### `MODEL_ROUTING.md`

Defines which evaluated task classes belong to deterministic software, local models, frontier models, specialist models, or human review.

**Status:** Create when more than one meaningful model route exists.

### `DISTRIBUTED_COMPUTE_AND_RESOURCE_GOVERNOR.md`

Defines Jefflix authority, transient workers, capabilities, leases, heartbeats, checkpoints, cancellation, priorities, preemption, Plex protection, and resource budgets.

**Status:** Create when a real second worker or measured resource contention earns the complexity.

## Capability and experience design

Create these as the product reaches the associated implementation.

### `INVESTIGATION_WORKSPACE_UX.md`

Refines Case creation, orientation, Brief, Threads, meaningful changes, and continuing an investigation.

### `CORKBOARD_AND_RELATIONSHIP_UX.md`

Defines Corkboard's hypothesis-workbench role, graph interaction, relationship Claims, lenses, proof inspection, and protection against hairballs and visual overclaiming.

### `EVIDENCE_VIEWER_UX.md`

Defines Lightbox or its successor across PDFs, HTML, data, images, audio, video, exact Anchors, provenance, processing warnings, comparison, and citation navigation.

### `AGENT_ACTIVITY_UX.md`

Defines how Research Runs, discoveries, blocked work, proposals, failures, and decisions appear without exposing unnecessary machinery or agent theater.

### `DESIGN_SYSTEM_AND_INTERACTION_PRINCIPLES.md`

Defines visual language, typography, spacing, motion, density, personality, accessibility, and implementation guidance required to maintain “Complex investigation. Simple interaction.”

These may remain sections of one broader UX specification if that is clearer than separate documents.

## Assurance, safety, and operations

### `RESEARCH_ETHICS_PRIVACY_AND_SAFETY.md`

Defines purpose binding, private-person and victim handling, sensitive information, harmful amplification, collection proportionality, retention, export, publication, correction, and responsible source use.

**Status:** Required before the Epstein fixture or broad sensitive-person research.

### `SECURITY_AND_SECRETS.md`

Defines identity, authorization, credentials, external-tool isolation, hostile-source handling, parser and browser sandboxing, network boundaries, egress, and incident handling.

**Status:** Required before generalized browsing, privileged connectors, or remote workers.

### `TESTING_AND_EVALUATION.md`

Defines unit and integration testing plus investigation-oriented evaluation for retrieval, citation, provenance, coverage, Claims, identity, contradiction, Research Runs, authority, safety, and UX.

It should operationalize the reference investigations without replacing their product purpose.

### `OPERATIONS_AND_RECOVERY.md`

Defines deployment, upgrades, monitoring, backups, restore, storage integrity, worker failure, durable-run recovery, and disaster response.

### `CAPABILITY_MATRIX.md`

Tracks implemented, experimental, planned, and intentionally unsupported behavior.

Use it as a current-state aid, not a substitute for ROADMAP or architecture.

## Documentation ownership

Different work benefits from different tools.

Chat and product work are best suited to:

- Vision;
- Product Constitution;
- product and epistemic decisions;
- UX philosophy;
- foundation reconciliation; and
- synthesis across competing options.

Research is best suited to:

- Investigation Methodology;
- OSINT capability and source research;
- prior-art analysis;
- security, ethics, and legal research;
- difficult architectural research; and
- independent critique.

Codex and implementation work are best suited to:

- Current State;
- implementation-derived architecture;
- schema and API mapping;
- migrations;
- compatibility tests;
- deployment and runbooks; and
- ADRs created alongside actual decisions.

These are responsibility strengths, not hard silos. The repository remains the common authority.

## Creation rule

Before creating a new document, ask:

1. What decision or implementation does it enable?
2. Would an existing document be a clearer home?
3. Will it remain useful after the immediate task?
4. Who is best positioned to author and maintain it?
5. Does it need external research or implementation inspection?
6. Can it remain concise and explicit about status?
7. What canonical document supersedes it if they conflict?
8. How will it be validated against code or a reference investigation?

If those questions do not produce a good reason for the document to exist, do not create it yet.
