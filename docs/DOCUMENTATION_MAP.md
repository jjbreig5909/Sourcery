# Sourcery Documentation Map

## Purpose

This document identifies the documentation Sourcery may require as the product develops.

It is a map, not a checklist.

Documents should be created when they are needed to make a decision, preserve important knowledge, coordinate implementation, or prevent repeated research.

Sourcery should not accumulate documentation merely because a comprehensive documentation architecture can be imagined.

Related topics should be consolidated when that produces a clearer project.

---

# Tier 0 — Canonical Foundation

These documents define what Sourcery is and should remain small enough to read regularly.

## VISION.md

Defines the problem, product thesis, intended capabilities, long-term direction, and what Sourcery is not.

Status: Required now.

## PRODUCT_CONSTITUTION.md

Defines durable product, investigative, UX, autonomy, and engineering principles.

Status: Required now.

## CURRENT_STATE.md

Describes the implementation that actually exists and evaluates its alignment with the current vision.

Status: Required now and periodically refreshed.

## DOCUMENTATION_MAP.md

Defines what project documentation exists or may eventually be required.

Status: Required now.

## ROADMAP.md

Defines only the currently understood delivery sequence and next meaningful milestones.

It should not attempt to predict the entire product.

Status: Create after the reboot architecture has been reviewed.

---

# Tier 1 — Core Design

These documents should exist before their associated architecture becomes difficult to change.

## INVESTIGATION_DOMAIN_MODEL.md

Defines the shared vocabulary and relationships between concepts such as:

Case, EvidenceArtifact, Source, Capture, Entity, Observation, Claim, Lead, Question, Hypothesis, Relationship, Finding, ResearchRun, ToolInvocation, and ResearchTask.

Status: Defined; refine before the associated implementation is difficult to change.

## EVIDENCE_AND_PROVENANCE.md

Defines evidence identity, source lineage, derived artifacts, citations, preservation, authenticity metadata, and reproducibility.

Status: High priority.

## CLAIMS_CONFIDENCE_AND_CONTRADICTION.md

Defines how Sourcery represents direct evidence, attribution, inference, uncertainty, corroboration, contradiction, limiting evidence, and confidence.

Status: High priority.

## INVESTIGATION_METHODOLOGY.md

Documents the research methodology Sourcery should encourage or automate, informed by OSINT, investigative journalism, intelligence analysis, scientific falsification, and related disciplines.

Status: Research-backed; high priority before substantial autonomy.

## AUTONOMOUS_RESEARCH_ARCHITECTURE.md

Defines how Sourcery plans, executes, evaluates, continues, pauses, resumes, and records autonomous investigations.

Status: Defined; refine alongside the action-and-permission model before broad OSINT autonomy.

## AGENT_ACTION_AND_PERMISSION_MODEL.md

Defines actions agents may perform, risk classes, approval boundaries, budgets, and human-in-the-loop transitions.

Status: High priority before broad OSINT autonomy.

## OSINT_CAPABILITY_CATALOG.md

Maintains the landscape of investigative capabilities available to Sourcery.

This should include tools, MCP servers, APIs, public databases, registries, archives, search systems, and specialized sources.

Each entry should identify what capability it provides rather than merely listing software.

Status: Research-backed and continuously evolving.

## SYSTEM_ARCHITECTURE.md

Defines major services/modules, boundaries, persistent state, queues, workers, external integrations, and deployment topology.

Status: Update when v2 architecture is settled.

## UX_AND_INFORMATION_ARCHITECTURE.md

Defines the main product surfaces, navigation model, progressive disclosure strategy, and relationship between Cases, research, evidence, Corkboard, Findings, agents, and sources.

Status: Defined; refine before substantial UI redevelopment.

---

# Tier 2 — Capability Design

Create these as implementation approaches the capability.

## ARTIFACT_AND_INGESTION_ARCHITECTURE.md

Defines support for documents, webpages, API records, structured datasets, images, audio/video, archives, and OSINT outputs.

Includes normalization and artifact lifecycle.

## SEARCH_AND_RETRIEVAL.md

Defines lexical search, fuzzy search, semantic retrieval, metadata search, graph traversal, ranking, duplicate collapse, contextual expansion, and evaluation.

## ENTITY_RESOLUTION_AND_GRAPH.md

Defines entities, mentions, aliases, identity confidence, merges, splits, relationships, and knowledge-graph behavior.

## RESEARCH_MEMORY.md

Defines what Sourcery remembers across investigations, including prior searches, investigated questions, leads, failed hypotheses, Findings, corrections, and research runs.

Status: Defined; refine before the ledger and retrieval projections become difficult to change.

## RESEARCH_PLANNING_AND_STOPPING.md

Defines task decomposition, research budgets, diminishing returns, stopping rules, escalation, and resumability.

## TOOL_AND_MCP_INTEGRATION.md

Defines the common contract through which Sourcery discovers, describes, authorizes, invokes, records, and evaluates external tools.

## WEB_CAPTURE_AND_ARCHIVAL.md

Defines webpage preservation, snapshots, hashes, timestamps, WARC/WACZ or equivalent capture, historical versions, and disappearing sources.

## DISTRIBUTED_COMPUTE_AND_RESOURCE_GOVERNOR.md

Defines Jefflix as primary runtime and the mechanism for recruiting trusted machines as transient workers.

Includes capabilities, leases, interruption, priorities, Plex protection, gaming/workload priority, and compute budgets.

## MODEL_ROUTING.md

Defines which work belongs to deterministic software, local models, frontier models, specialist models, or human review.

## INVESTIGATION_WORKSPACE_UX.md

Defines the primary interactive experience for starting, understanding, and continuing an investigation.

## CORKBOARD_AND_RELATIONSHIP_UX.md

Defines graph interaction, relationship states, lenses, progressive disclosure, proof inspection, and protection against graph-hairball failure.

## EVIDENCE_VIEWER_UX.md

Defines Lightbox or its successor, source inspection, extracted text, highlights, provenance, context, processing warnings, and citation navigation.

## AGENT_ACTIVITY_UX.md

Defines how autonomous work, discoveries, pending decisions, research plans, background activity, and results are shown without exposing unnecessary internal machinery.

## DESIGN_SYSTEM_AND_INTERACTION_PRINCIPLES.md

Defines visual language, typography, spacing, motion, density, interaction patterns, personality, and implementation guidance required to maintain “Complex investigation. Simple interaction.”

---

# Tier 3 — Assurance and Operations

Create or expand these as Sourcery becomes more autonomous and dependable.

## RESEARCH_ETHICS_PRIVACY_AND_SAFETY.md

Defines responsible investigation, handling of private individuals, sensitive information, harmful amplification, publication boundaries, and ethical source usage.

## SECURITY_AND_SECRETS.md

Defines credentials, API keys, external-tool isolation, hostile-source handling, permissions, and network boundaries.

## TESTING_AND_EVALUATION.md

Defines unit/integration testing plus investigation-oriented evaluation including retrieval fixtures, provenance checks, entity-resolution tests, research-agent evaluation, and UX acceptance criteria.

## OPERATIONS_AND_RECOVERY.md

Defines deployment, upgrades, monitoring, backups, restore procedures, storage integrity, worker failure behavior, and recovery.

## CAPABILITY_MATRIX.md

Tracks what Sourcery currently supports, what is experimental, what is planned, and what is intentionally unsupported.

## REFERENCE_INVESTIGATIONS.md

Defines representative Cases used to evaluate Sourcery.

These should cover small clean investigations, large messy corpora, scanned material, live OSINT research, contradictory evidence, entity-resolution ambiguity, and autonomous research.

Status: Defined; expand fixtures as real failures and capabilities emerge.

## ARCHITECTURE_DECISION_RECORDS/

Stores short, durable records of consequential architectural decisions and why they were made.

Use ADRs instead of repeatedly rewriting architecture documents for individual decisions.

---

# Documentation Ownership

Different work benefits from different tools.

Chat/Product work is best suited to:

- Vision
- Product Constitution
- product decisions
- UX philosophy
- synthesis across competing options

Pro research is best suited to:

- Investigation Methodology
- OSINT capability research
- external-tool and data-source research
- prior-art analysis
- security/ethics research
- difficult architectural research
- independent critique of major designs

Codex is best suited to:

- Current State
- implementation-derived architecture documentation
- API/tool contracts
- migration documentation
- tests and evaluation harness documentation
- deployment/runbooks
- ADRs created alongside implementation

The repository is the canonical shared memory between all of them.

---

# Creation Rule

Before creating a new document, ask:

1. What decision or implementation does this document enable?
2. Would an existing document be a better home?
3. Will this information remain useful after the immediate task?
4. Who is best positioned to author it?
5. Does it need external research?
6. Can it remain concise?

If those questions do not produce a good reason for the document to exist, do not create it yet.
