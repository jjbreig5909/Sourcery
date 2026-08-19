# Sourcery v2 — Independent Foundation Review

I reviewed the reboot branch in the requested canonical order, then checked the implementation and tests where the documents could be contradicted by code. External systems are treated as prior art, not product templates.

**Priority labels**

- **MUST** — ignoring this is likely to create foundational rework or undermine investigative integrity.
- **SHOULD** — materially improves the product and reduces later complexity.
- **COULD** — useful, but safely deferrable.

## 1. Executive assessment

**Verdict: proceed with the reboot direction, but put a foundation gate in front of major structural development.**

Sourcery has a coherent and genuinely differentiated product thesis. “Complex investigation. Simple interaction.” is not merely good positioning; it is a useful architectural constraint. The Constitution also gets the core tradeoffs right: evidence before narrative, cheap hypotheses but expensive certainty, contradictory evidence as first-class, autonomy as delegation, and friction proportional to consequence. 

The current implementation is not obsolete prototype work. It is the strongest part of the future product: an **epistemic kernel** consisting of immutable source acquisition, page-level evidence, processing lineage, coverage-aware search, durable jobs, cited Findings, and reviewed Corkboard hypotheses. Those foundations should be generalized and preserved, not replaced. 

The main risk is that the Vision currently bundles at least five difficult products:

1. A durable evidence and corpus system.
2. An investigative knowledge and claim model.
3. An autonomous research runtime.
4. An OSINT integration platform.
5. A polished investigation workspace, eventually using distributed compute.

Trying to build all five simultaneously will cause early tools, UI sketches, or agent prompts to dictate the domain model. That is exactly backward. The epistemic grammar must dictate the agents, integrations, UI, and storage projections.

The most important conceptual correction is this:

> **Evidence is not a stage in an investigation and not a self-contained object type. Evidence is a role that an artifact, observation, or assertion plays relative to a claim.**

The Vision’s sequence—Question → Research → Observation → Evidence → Lead → Hypothesis → …—works as a product story, but it should not become the database ontology. The same filing, email, image, or extracted statement can support one claim, contradict another, limit a third, and merely contextualize a fourth. 

Four decisions should precede major v2 structure:

- **MUST:** Define the durable distinction among artifact, observation, attributed assertion, analytic claim, hypothesis, evidence relationship, and Finding.
- **MUST:** Define who or what may promote proposed knowledge into accepted investigation state.
- **MUST:** Define a host-enforced tool and autonomy policy; MCP and prompt instructions are not security boundaries.
- **MUST:** Decide what the primary investigation surface is and explicitly reject graph-first, chat-only, and dashboard-first designs.

This should not block continued hardening of intake, provenance, coverage, review ledgers, and existing tests. It should block a generalized agent swarm, broad plugin catalog, graph-database migration, or distributed scheduler from becoming the de facto architecture.

## 2. What Sourcery is getting unusually right

### Evidence integrity exists in code, not merely in product language

The intake path preserves source bytes by SHA-256, records capture details, validates content, separates derived processing, and keeps the original artifact available. The Librarian also marks source content as untrusted evidence rather than instructions. That is already substantially more disciplined than most “research agent” projects.  

### Absence is qualified by actual searchable scope

`Case Pulse` and coverage reporting distinguish known pages from searchable pages, expose OCR and capture failures, and explicitly warn that a missing match is not evidence of absence outside the searched scope. This is rare and extremely valuable.  

### The Corkboard has a real epistemic promotion boundary

New relationships begin as hypotheses. A proposed promotion can require exact excerpts that actually occur on the cited page, explicit inference language, evidence roles, a human decision, optimistic versioning, and an immutable decision trail. Competing proposals become stale rather than silently overwriting one another. The tests verify these behaviors.   

This review mechanism is a better seed for Sourcery v2 than any off-the-shelf agent framework.

### The implementation occasionally resists overclaiming exceptionally well

Document comparison reports observed text differences without inferring redaction or intent. Source-diversity analysis explicitly refuses to declare sources independent merely because URLs or publishers differ. Unknown timeline dates remain unknown rather than being inferred from acquisition order. These are exactly the kinds of epistemic constraints that should become pervasive. 

### The product does not confuse autonomy with unrestricted authority

The Constitution’s “autonomy as delegation” framing is correct. Low-risk research should be easy to delegate, while consequential conclusions and actions remain proportionately reviewed. That aligns with serious investigative practice: Bellingcat requires a sound evidential basis for accusations, proportionate consideration of harm, editorial review, and human verification of AI-assisted research. 

### The infrastructure instincts are sound

PostgreSQL, content-addressed artifacts, conventional workers, explicit receipts, and incremental migration are appropriate. Sourcery’s differentiation should come from investigative capability and user experience, not from inventing unusual infrastructure.

### The project understands that failed work is still research memory

The Vision and Constitution both recognize failed leads, contradictions, limitations, and passive rechecks as durable investigation history rather than disposable agent chatter. That is foundationally correct.  

## 3. Important assumptions that should be challenged

### **MUST — Challenge the idea that “evidence” is a lifecycle stage**

An acquired PDF is an artifact. A table cell extracted from it is an observation. A sentence in it may be an attributed assertion. None becomes evidence until it is connected to a specific claim with an explanation of how it supports, contradicts, limits, or contextualizes that claim.

If Sourcery instead creates a generic bucket called `Evidence`, it will eventually contain incompatible things: raw files, quotations, model summaries, assertions, screenshots, citations, and conclusions.

### **MUST — Challenge the assumption that graph edges are facts**

A graph edge such as “Person A controls Company B” is not merely a connection. It is an assertion requiring:

- Attribution.
- Scope and qualifiers.
- Valid time.
- Supporting and contradicting evidence.
- Review status.
- Provenance.
- Potential alternate interpretations.

The edge displayed on-screen should be a projection of that richer assertion, not the authoritative record itself.

### **MUST — Challenge a single confidence score**

Sourcery should not collapse all uncertainty into “82% confidence.” At minimum, these are separate:

- Extraction quality.
- Source credibility.
- Evidence relevance or directness.
- Source independence.
- Entity-match confidence.
- Analytic confidence.
- Coverage completeness.

A correctly extracted statement from an unreliable source is different from an uncertain extraction from an authoritative source. Averaging those into one number would create false precision.

### **MUST — Challenge the current status vocabulary**

The Finding statuses `lead`, `draft`, `verified`, `published`, `corrected`, and `retired` mix at least two dimensions:

- Editorial or workflow state.
- Epistemic assessment.

“Published” says nothing about truth. “Verified” says nothing about whether something has been published. These should be separate dimensions. The current Finding API also allows an MCP caller to create a canonical Finding directly at `verified` or `published`, without the proposal-and-decision boundary used for Corkboard promotion.  

### **MUST — Challenge the idea that cases are the natural ownership boundary for everything**

Cases are useful policy and workspace boundaries. They are not necessarily the correct identity boundary for sources, artifacts, people, organizations, or public datasets.

The same SEC filing, corporate officer, court case, or archived page may matter to many investigations. Sourcery needs to distinguish:

- Globally preserved material.
- Case-specific inclusion and interpretation.
- Cross-case analytic knowledge.
- Information intentionally isolated by policy.

The existing case-local model is a sensible v1 simplification, but it should not silently define v2.

### **MUST — Challenge the idea that MCP is the tool architecture**

MCP is a standardized transport and capability interface. Its current specification supports tools, resources, prompts, progress, cancellation, and authorization concepts, but explicitly warns that tool descriptions and annotations may be untrusted. The annotations themselves are only hints and must not determine policy when received from an untrusted server. 

Sourcery still needs its own:

- Capability registry.
- Trust model.
- Credential scopes.
- Network controls.
- Risk classification.
- Invocation receipts.
- Data-release policy.
- Approval rules.

### **MUST — Challenge the assumption that prompts can enforce investigative rigor**

The old PRD placed substantial responsibility in agent instructions and “Strict” behavior. The reboot correctly moves toward durable investigation state, but that move is not yet complete. Prompt instructions should teach good research behavior; they must not be the only thing preventing unsupported claims, destructive writes, identity merges, or runaway research. 

### **SHOULD — Challenge multi-agent as the default form of autonomy**

Multi-agent research can improve breadth on genuinely parallel work, but it is much more expensive and introduces coordination, evaluation, and reliability problems. Anthropic reports that its multi-agent research system uses roughly 15 times the tokens of ordinary chat and describes early failures including spawning dozens of agents, endless searches for nonexistent sources, and duplicated work. It also says tightly dependent tasks are poor fits. 

Sourcery should default to one durable orchestrator using tools and deterministic workers. Additional agents should be created only when the plan identifies independent research branches.

### **SHOULD — Challenge “local model” as a meaningful quality category**

Local is a deployment property, not a capability guarantee. A local model may be ideal for extraction, transcription, embeddings, candidate generation, or private triage and still be unacceptable for nuanced entity resolution or consequential synthesis. Routing should be task- and evaluation-driven.

### **SHOULD — Challenge the idea that more sources equal stronger corroboration**

Ten articles copied from the same press release are not ten independent sources. Mirrors, wire-service reuse, shared datasets, and circular reporting must remain visible. The existing source-independence helper’s refusal to issue a binary verdict is the right instinct. 

### **SHOULD — Challenge passive research as automatically beneficial**

An idle agent that is merely told to “continue useful research” will create noise, spend resources, wander outside scope, and potentially accumulate sensitive personal information. Passive work should always derive from a bounded standing question, watch, freshness condition, collection policy, and stopping rule.

### **SHOULD — Challenge the equation of simplicity with invisibility**

“Simple interaction” should mean that the next decision is obvious and the system handles machinery automatically. It must not mean hiding source scope, uncertainty, failed acquisition, model involvement, or the difference between a lead and a finding.

## 4. Missing concepts or capabilities

### **MUST — Generalized artifact, version, and representation semantics**

The current `Asset → Document → Page` structure is strong for PDFs. Sourcery needs an evolutionary generalization that can cover:

- HTML and browser captures.
- API responses and datasets.
- Images, audio, and video.
- Emails and attachments.
- Spreadsheets and structured records.
- Screenshots, DOM snapshots, WARC/WACZ, transcripts, and derived renderings.

This should preserve the current PDF behavior rather than forcing every artifact into an indistinguishable generic blob.

### **MUST — Generalized evidence anchors**

Page numbers are excellent PDF anchors but insufficient for the wider Vision. Sourcery needs a media-aware anchor abstraction supporting combinations such as:

- Page and bounding region.
- Exact text plus prefix and suffix.
- DOM/CSS/XPath location.
- Spreadsheet row, column, and cell.
- JSON pointer.
- Audio/video time range.
- Image region.
- Dataset record and field.

The W3C Web Annotation selector model already demonstrates a useful common vocabulary for text quotes, text positions, DOM paths, time ranges, and other resource segments. Sourcery can borrow that pattern without adopting an RDF stack. 

### **MUST — Source assertion versus analytic claim**

Sourcery must distinguish:

- “The source says X.”
- “Sourcery or the investigator assesses X.”
- “A tool extracted X.”
- “X is established within the searched scope.”

A source can be accurately quoted while being wrong. An extraction can be technically uncertain while the underlying source is authoritative. Without this distinction, provenance will not survive synthesis.

### **MUST — A first-class evidence relationship**

An evidence relationship should connect an anchored source item or observation to a claim and record:

- Role: supporting, contradicting, limiting, contextual, or background.
- Rationale.
- Directness.
- Attribution.
- Source lineage and likely dependency.
- Relevant temporal or jurisdictional scope.
- Author or agent.
- Review state.

Contradiction must be allowed to coexist with support. It should not cause the system to overwrite one side with a single winner.

### **MUST — Temporal semantics**

Sourcery needs to stop treating “date” as one field. Investigative material commonly has several:

- Event or valid time.
- Source publication time.
- Filing or effective date.
- Capture time.
- First and last observation time.
- Processing time.
- Analytic recording time.
- Supersession or correction time.

Temporal qualifiers are also essential to avoid false contradictions: “A owned B” and “C owned B” may both be correct in different periods.

### **MUST — Coverage snapshots**

Every absence claim and many Findings should reference the coverage state that existed when the assessment was made:

- Which collections were included.
- Which date range.
- Which pages or records were searchable.
- Which sources failed.
- Which tools were unavailable.
- Which queries or entity aliases were used.

Current Case coverage is an excellent foundation, but v2 needs durable, query- or run-specific coverage receipts.

### **MUST — Source ancestry and dependency**

Sourcery needs to represent that:

- One article quotes another.
- A database imports another database.
- Several outlets repeat the same government release.
- A revised document supersedes an earlier version.
- Two records are different renderings of the same underlying artifact.

Existing explicit document genealogy and cautious source-diversity indicators should evolve into this rather than being discarded.  

### **MUST — Non-destructive entity resolution**

The present concept-and-alias mechanism is curated and conservative, but it lacks a full decision ledger for:

- Candidate matches.
- Positive matches.
- Negative matches.
- Unresolved or ambiguous matches.
- Splits and reversals.
- Match rationale and evidence.
- Algorithm or model version.

Nomenklatura’s useful lesson is that source records remain untouched while positive, negative, unsure, and undecided judgments are retained and revisitable. 

### **MUST — Durable research process state**

Sourcery needs first-class concepts for:

- Research question.
- Lead.
- Plan.
- Task.
- Run and step.
- Tool invocation.
- Search attempt.
- Collection decision.
- Stop decision.
- Failure or dead end.
- Review decision.
- Standing watch.

A chat transcript is not this state. A vector database is not this state. A job row alone is not this state.

### **MUST — A unified promotion and correction model**

Corkboard edge promotion is structurally reviewed, while initial Findings, entity concepts, and some document relationships can be created directly through MCP. Finding rechecks are reviewed, but initial creation is not. The authority model is therefore inconsistent.   

The generic rule should be:

> Agents and tools may propose consequential knowledge. An explicit authority may accept, edit, reject, supersede, or retract it.

That authority can sometimes be an automated policy for low-risk derived data, but it must be explicit.

### **SHOULD — Model invocation provenance**

Every consequential model-produced result should be traceable to:

- Provider and model.
- Model or deployment version where available.
- Prompt/template version.
- Tool and input artifact references.
- Output artifact.
- Structured settings.
- Cost and token usage.
- Local versus remote execution.
- Data-release policy.
- Review outcome.

The product should not depend on preserving private chain-of-thought.

### **SHOULD — Publication, disclosure, and redaction semantics**

Research state and published output should be separate. Sourcery will eventually need to know whether a claim or artifact is:

- Private.
- Shareable with collaborators.
- Redacted.
- Exportable.
- Publicly published.
- Corrected or withdrawn.

### **COULD — Domain-specific vocabularies**

Company ownership, court proceedings, cyber indicators, procurement, and geospatial events will require specialized schemas. Those should be extensions around a small epistemic kernel, not reasons to create a universal ontology up front.

## 5. Where the new Vision conflicts with the current implementation

| Vision expectation | Current implementation | Review |
|---|---|---|
| Broad evidence and data ingestion | Intake is intentionally PDF- and HTTP-oriented, with strong immutable handling for that lane.  | **Healthy starting point, not yet generalized.** Evolve capture and representation abstractions around it. |
| Durable Observation, Lead, Hypothesis, Claim, and Finding states | The durable analytic structures are mainly Corkboard edges, Thread Pulls/Watches, and monolithic Markdown Findings.  | **Foundational gap.** Do not make agent memory compensate for it. |
| Contradictory evidence is first-class | Corkboard proposals support evidence roles, but Finding `counterevidence` is an unvalidated list of prose strings rather than citation-anchored evidence.   | **Material inconsistency.** Contradiction should use the same anchored relationship model as support. |
| Humans own consequential conclusions | Edge promotion and Finding rechecks are gated, but initial Findings can be directly created through MCP at `verified` or `published`. Entity concepts and document relationships also lack equivalent proposal decisions.    | **MUST resolve.** The Constitution is not uniformly enforced. |
| Safe live OSINT acquisition | The current HTTP path validates the requested host but uses redirect-following behavior; it does not constitute a generalized egress, redirect, or private-network security boundary.  | **Safe enough for a bounded trusted feed, not for arbitrary agentic browsing.** |
| General tool ecosystem | MCP exposes a bounded Librarian facade over Sourcery’s corpus and selected writes. There is no generic registry, credentials broker, policy engine, or tool invocation domain object.   | **Correctly narrow today.** Treat Librarian as the first trusted provider, not the final runtime. |
| Persistent investigation memory | Findings, edges, jobs, pulls, watches, and decisions persist, but plans, searches, failed leads, stop reasons, and general research runs do not form one durable model.  | **Partial foundation.** Memory must be structured investigation state, not retained conversations. |
| Cross-case compounding | Case-local entities can be associated with global concepts, but the resolution operation has limited judgment history and many source/document structures remain case-bound.  | **Promising bridge, incomplete identity model.** |
| Opportunistic distributed compute | Jobs have durable leases, ownership checks, retries, priorities, and idempotency, but no worker capability negotiation, heartbeat, cancellation, checkpoint contract, resource reservation, or preemption semantics.  | **Good seed, not a distributed runtime.** |
| Unusually simple investigation workspace | The UI remains focused on Lightbox and Corkboard rather than the broader investigation shell described by the Vision.  | **Expected gap.** Do not fill it with a generic dashboard. |

The old PRD also assumed an agent-first interface, only a small number of bespoke screens, and significant epistemic discipline enforced through instructions rather than durable claim machinery. The new Vision has superseded that assumption. The old document remains valuable historical context, but it should not quietly determine v2’s interaction or state architecture. 

## 6. Relevant prior art and what Sourcery should learn

### Aleph and FollowTheMoney: preserve source-level statements

Aleph organizes searchable datasets and private investigations, supporting documents, entities, lists, alerts, timelines, and network diagrams. Its dataset pages surface update information, access restrictions, and collection characteristics rather than treating every record as generic global truth. 

FollowTheMoney’s statement model retains metadata for individual property values, including dataset, origin, original value, language, first and last observation, and canonical identity. That enables aggregation without losing where each value came from. 

**Lesson for Sourcery:** use statement-like records for attributed source data and provenance, but do not copy FollowTheMoney’s full schema as Sourcery’s universal domain model. Sourcery has an additional analytic layer—claims, hypotheses, contradiction, review, and research history—that must remain distinct.

### Nomenklatura: identity resolution is a judgment ledger

Nomenklatura stores positive, negative, unsure, and undecided entity-match judgments without rewriting source records. Canonical clusters are derived from those decisions and can be revisited. 

**Lesson:** do not implement `merge entities` as destructive CRUD. Preserve candidates, decisions, rationale, evidence, algorithm versions, and reversibility.

### Bellingcat, the Berkeley Protocol, and intelligence tradecraft: methodology belongs in product state

Bellingcat emphasizes documented evidence in context, a sound evidential basis for accusations, right of reply, proportionate investigation, privacy and harm considerations, correction, and human verification of AI-supported research. 

The Berkeley Protocol frames identification, collection, preservation, verification, and analysis as minimum professional stages for digital open-source investigations. 

ODNI’s analytic standards separately call for describing source quality and methodology, expressing uncertainty, distinguishing underlying information from assumptions and judgments, considering alternatives, and explaining changes in assessments. 

**Lesson:** these should not live only in a methodology document. Sourcery should be able to record purpose, source quality, assumptions, alternatives, uncertainty reasons, harm considerations, and changed judgments as durable fields and decisions.

It should borrow the rigor without inheriting intelligence-community bureaucracy or terminology.

### DocumentCloud and MuckRock: narrow workbenches beat generic automation screens

DocumentCloud’s strength is a clear document-centered workflow: organize, analyze, annotate, search, publish, and use extensions for bounded tasks. Some Add-Ons return page-level results, annotations, or structured files. Its AI Add-On exposes scope limits and offers a cost dry run before execution. 

Its current Add-On documentation also exposes an important danger: extensions may have broad account access, even when the user selected only a subset of documents. 

**Lessons:**

- Give each tool a small, understandable job.
- Show intended scope and estimated cost before expensive work.
- Make results land back on the relevant evidence.
- Do not let a selected input set create the illusion of least privilege.
- Treat extension permissions as a first-class product concern.

### Hunchly, Browsertrix, and WARC: preservation should happen during research

Hunchly automatically records URLs, timestamps, hashes, and full-page captures during browsing, reducing the chance that investigators forget to preserve what they saw. 

WARC provides a standard aggregate format for preserving web request, response, metadata, revisit, conversion, and related records. Browsertrix provides open-source, self-hostable browser archiving with crawl workflows, archived collections, and quality review. 

**Lesson:** preservation should be a side effect of meaningful research, not a separate clerical task the user must remember later. Sourcery nevertheless needs capture tiers; not every ordinary page lookup requires a full forensic crawl.

### SpiderFoot: integrations generate candidates, not knowledge

SpiderFoot’s module ecosystem and publisher/subscriber flow can fan discoveries across hundreds of OSINT sources and transformations. That is useful for broad reconnaissance, but it also illustrates how quickly speculative associations and data volume can explode. 

**Lesson:** SpiderFoot or similar tools should be integrated as discovery and enrichment engines whose outputs become candidate observations. They should never directly populate accepted identities, relationships, or Findings.

### OpenCTI: use a draft workbench before the knowledge base

OpenCTI separates imported connector results into analyst workbenches where proposed entities can be reviewed and changed before being validated into the knowledge base. Its connectors are also categorized by operation—import, enrichment, stream, file import, and export. 

**Lesson:** Sourcery needs a generic staging boundary for tool and agent proposals. The existing Corkboard proposal ledger already contains much of the right behavior.

### Maltego and graph-investigation products: graphs are powerful lenses, not truth stores

Graph tools are effective for exploring actors, accounts, infrastructure, transactions, and transformations. Their danger is that a visual line looks authoritative even when it came from a weak match, automated transform, or outdated source. 

**Lesson:** every displayed connection must carry status and provenance, and the graph should be one lens over structured assertions. Sourcery’s Corkboard can remain an intentionally speculative hypothesis workspace; it should not become the universal authoring surface.

### Research-agent systems: durable state and bounded effort matter more than an agent zoo

Anthropic’s production experience supports dynamic planning and parallel research for broad, independent branches, but also documents high token use, coordination failures, runaway searching, and the need for effort budgets, checkpoints, tracing, and outcome-oriented evaluation. It also found value in storing durable artifacts directly rather than repeatedly compressing them through the lead agent. 

LangGraph explicitly distinguishes thread checkpoints from durable cross-thread application memory, while Temporal demonstrates durable execution that resumes after failure. These are useful conceptual distinctions even if Sourcery adopts neither framework. 

**Lesson:** persistent investigation state must be independent of agent context. Logical roles such as planner, executor, verifier, critic, and synthesizer do not each require a separate long-running agent.

### MCP: standardize communication, not trust

The current MCP specification is useful for discovering and invoking tools and for progress, cancellation, and authorization interoperability. Its own specification says tool annotations are only hints, and current MCP security guidance emphasizes that annotations neither prevent prompt injection nor enforce network or data-release restrictions. 

**Lesson:** MCP should sit behind Sourcery’s capability and policy layer. It should not replace it.

### W3C PROV, Web Annotation, and Wikidata: borrow semantic patterns

PROV distinguishes entities, activities, agents, plans, derivations, revisions, and primary sources. Web Annotation provides interoperable selectors. Wikidata models statements with qualifiers, references, ranks, unknown values, and explicit no-value semantics. 

**Lesson:** Sourcery should borrow these distinctions but avoid an ontology project. A conventional relational implementation can express them.

### Public investigative data sources: coverage is part of the source

EDGAR exposes real-time submissions and XBRL APIs plus nightly bulk archives. FEC data includes documented methodology for its calculated totals. CourtListener explicitly separates its collections and coverage documentation. GovInfo provides packages containing multiple representations and preservation metadata. 

**Lesson:** a connector definition must record far more than an endpoint. It needs update cadence, historical coverage, methodology, rights, known omissions, identifiers, rate limits, and capture strategy.

## 7. Recommended changes to the Investigation Domain Model

### The core epistemic distinction

Consider an SEC filing:

- The downloaded filing is an **Artifact**.
- The preserved PDF and HTML are **Representations** of it.
- A table cell at a specific page and region is an **Anchor**.
- “Revenue: $500 million” extracted from the cell is an **Observation**.
- “The company reported $500 million in revenue” is an attributed **Source Assertion**.
- “Revenue accelerated relative to the prior period” is an **Analytic Claim**.
- The table cell **supports** that claim through an **Evidence Relationship**.
- “The increase resulted from acquisition X” may be a **Hypothesis**.
- A reviewed synthesis of several claims becomes a **Finding**.

That grammar is small enough to understand and broad enough to survive new tools.

### Recommended conceptual layers

#### **MUST — Investigation and policy envelope**

First-class concepts:

- Investigation or Case.
- Purpose and research questions.
- Scope and approved collection boundaries.
- Sensitivity and public-interest profile.
- Applicable retention, sharing, and tool policies.
- Participants and machine principals.

The existing `Case` can evolve into this.

#### **MUST — Source and preservation layer**

First-class concepts:

- Source identity or custodian.
- Dataset or collection.
- Acquisition attempt.
- Capture.
- Artifact.
- Artifact version or representation.
- Processing run.
- Evidence anchor.
- Coverage snapshot.

The existing `Source`, `Capture`, `Asset`, `Document`, `Page`, and processing lineage should map into this layer additively.

#### **MUST — Epistemic layer**

First-class concepts:

- Observation.
- Source assertion.
- Analytic claim and claim version.
- Hypothesis.
- Competing-hypothesis set.
- Evidence relationship.
- Assumption.
- Uncertainty reason.
- Finding.

A Finding should become a reviewed synthesis or snapshot over claims, not the only durable location where conclusions exist.

#### **MUST — Identity layer**

First-class concepts:

- Source entity record.
- Entity mention.
- Candidate identity match.
- Resolution decision.
- Canonical identity cluster.
- Alias with provenance.
- Role or capacity with time scope.

Do not destroy source identities when deriving a canonical cluster.

#### **MUST — Research execution layer**

First-class concepts:

- Question.
- Lead.
- Plan and plan revision.
- Task.
- Run and step.
- Tool invocation.
- Collection or scope decision.
- Failure and dead end.
- Stop decision.
- Watch or trigger.
- Result artifact.

#### **MUST — Review and publication layer**

First-class concepts:

- Proposal.
- Review decision.
- Reviewer or automated policy.
- Accepted version.
- Supersession.
- Correction and retraction.
- Publication or export event.
- Redaction decision.

The existing edge proposal and decision ledger is the strongest implementation seed.

### Required invariants

- **MUST:** Raw acquired material is immutable; corrections create new versions or annotations.
- **MUST:** Every consequential derived statement traces to source anchors, tool runs, or explicit human input.
- **MUST:** Source assertions and analytic claims remain distinct.
- **MUST:** Evidence role is relative to a claim.
- **MUST:** Contradictory claims and evidence may coexist.
- **MUST:** Entity resolution never destroys source records or previous decisions.
- **MUST:** Accepted knowledge changes through a recorded decision, not silent overwrite.
- **MUST:** Absence claims retain the relevant coverage snapshot.
- **MUST:** Findings remain reproducible from structured claims and evidence, even if Markdown continues as the canonical human-readable artifact.
- **SHOULD:** Retrieval indexes, embeddings, graph projections, and summaries are disposable derived views.
- **SHOULD:** Append-only ledgers should be reserved for consequential epistemic and authority changes; ordinary draft editing does not need full event sourcing.

### Split workflow status from epistemic assessment

A claim or Finding should have separate dimensions such as:

- **Workflow:** draft, in review, accepted, published, corrected, retired.
- **Assessment:** unassessed, supported, contested, unsupported, unresolved, superseded.
- **Confidence expression:** qualitative level plus reasons, not merely a number.
- **Coverage:** sufficient for the question, limited, or materially incomplete.

### Treat relationships as first-class assertions

A displayed graph edge should derive from a relationship assertion containing:

- Subject, predicate, object.
- Attribution.
- Time and scope qualifiers.
- Evidence relationships.
- Review state.
- Author or agent.
- Version history.

This does not require a graph database. PostgreSQL should remain authoritative until demonstrated query or scale requirements justify a separate graph projection.

## 8. Recommended autonomy architecture principles

### **MUST — Use typed delegation contracts**

Every autonomous assignment should specify:

- Objective.
- Investigation and question.
- Allowed tools and collections.
- Sensitive-data rules.
- Cost, time, and request budgets.
- Expected output type.
- Required evidence and coverage.
- Stop conditions.
- Escalation conditions.
- Promotion authority.

“Research this until useful” is not a task contract.

### **MUST — Separate planning, execution, and acceptance**

An agent may:

- Propose a plan.
- Execute approved or low-risk tasks.
- Create observations, candidate entities, leads, hypotheses, and draft claims.
- Recommend follow-up.

It should not silently promote its output into reviewed knowledge merely because it authored the research.

### **MUST — Make autonomy resumable and inspectable**

Plans, checkpoints, completed tasks, failures, and remaining work must persist independently of a model context. Long-running work should resume after tool, worker, model, or server failure rather than restart from scratch. Production agent systems and durable workflow systems both reinforce this requirement. 

### **MUST — Define explicit stopping criteria**

A research run should stop or escalate when one or more conditions apply:

- The question’s acceptance criteria are met.
- Budget, time, tool-call, or source limits are reached.
- Additional searches produce little new information.
- Required source classes have been attempted.
- A material contradiction remains unresolved.
- A competing hypothesis has not been tested.
- Relevant sources are unavailable or blocked.
- The task requires sensitive collection or consequential action.
- The system cannot produce a supportable answer and should abstain.
- Human judgment is more valuable than additional automated work.

The stop decision itself should be retained.

### **MUST — Treat passive research as standing delegated work**

A passive watch should include:

- What change it is looking for.
- Which sources or queries it may use.
- Freshness requirements.
- Novelty threshold.
- Resource limits.
- Expiration or review date.
- What result merits notification.
- What it may update automatically.

### **SHOULD — Use the least-agent principle**

Use deterministic code first, one agent second, and multiple agents only when the work has genuinely independent branches or exceeds one context. Multi-agent effort should scale with question value and complexity, not product enthusiasm. 

### **SHOULD — Logical roles, not permanent personas**

Planner, collector, verifier, critic, entity resolver, and synthesizer are useful responsibility boundaries. They need not become six persistent agents with separate memories and personalities.

### **SHOULD — Give contradiction search an explicit budget**

A run producing a positive hypothesis should reserve some effort for:

- Disconfirming queries.
- Alternative explanations.
- Source-dependency checks.
- Date and jurisdiction mismatches.
- Identity ambiguity.
- Negative evidence and coverage limitations.

### **SHOULD — Evaluate outcomes and process quality**

Reference investigations should score:

- Factual and citation accuracy.
- Source quality.
- Correct distinction among source assertion, inference, and finding.
- Coverage honesty.
- Contradiction discovery.
- Entity-resolution safety.
- Tool efficiency.
- Correct stopping or abstention.
- Correct authority behavior.

### **MUST — Do not require private reasoning logs**

Store plans, decisions, actions, tool inputs, tool outputs, evidence, and concise rationales. Sourcery should not require or expose hidden model chain-of-thought to be auditable.

## 9. Recommended OSINT and tool architecture principles

### **MUST — Create a host-owned capability registry**

Each tool or connector should have trusted metadata covering:

- Capability name and version.
- Operation class: discover, acquire, enrich, monitor, transform, export, or interact.
- Typed inputs and outputs.
- Read-only, additive, destructive, or externally communicative behavior.
- Closed-world versus open-world reach.
- Authentication scopes.
- Data it may read.
- Data it may release.
- Network destinations.
- Cost and quota model.
- Rate limits.
- Reproducibility.
- Raw-output preservation.
- Sensitivity and legal considerations.
- Required approval policy.
- Worker requirements.

MCP annotations can inform this for trusted servers, but Sourcery’s registry must remain authoritative.

### **MUST — Separate discovery, acquisition, and normalization**

A search result is not yet an acquired source. An acquired source is not yet a normalized observation. A normalized observation is not an accepted claim.

This separation prevents transient snippets, stale search indexes, or third-party tool interpretations from entering the knowledge base as facts.

### **MUST — Record every meaningful tool invocation**

A durable invocation receipt should contain:

- Tool and version.
- Trusted capability definition.
- Acting user, agent, and worker.
- Inputs and input artifact hashes.
- Start and end times.
- Network targets.
- Cost or quota use.
- Raw output artifact.
- Normalized outputs.
- Error and retry history.
- Policy and approval decisions.
- Parent plan and task.
- Reproducibility qualification.

### **MUST — Preserve raw output before transformation**

Where legally and technically appropriate, store the original API response, page capture, file, or command output before extracting entities or claims. Normalized data should link back to that raw record.

### **MUST — Treat all external content as hostile input**

The current Librarian already wraps source text as untrusted evidence. Generalized tools must extend this with:

- Browser and parser isolation.
- File-type validation.
- Malware and archive limits.
- Redirect and DNS revalidation.
- Private-network blocking.
- Egress policy.
- Output-size and recursion limits.
- Prompt-injection taint tracking.
- No credentials in source-visible model context.

MCP guidance is explicit that metadata and annotations do not prevent injection or enforce security; network controls and sandboxing remain necessary. 

### **MUST — Use least-privilege credentials**

Each connector should use a dedicated identity or constrained token. Do not pass a universal user credential to agents or shared workers. MCP’s authorization guidance specifically requires audience-bound tokens and forbids treating arbitrary passthrough tokens as acceptable. 

### **SHOULD — Use capture tiers**

A practical model:

1. **Lookup receipt:** URL/API target, timestamp, response metadata, and result summary.
2. **Standard capture:** immutable response bytes or page representation, headers, hash, and screenshot where useful.
3. **Browser archive:** DOM, dependent resources, interactions, screenshot, and replayable archive.
4. **Forensic capture:** WARC/WACZ, detailed request/response records, collection environment, QA, and stronger chain-of-custody documentation.

The task and consequence determine the tier.

### **SHOULD — Create source profiles**

Every major public source should record:

- Publisher and custodian.
- Official versus third-party status.
- Geographic and temporal coverage.
- Update frequency.
- Identifier conventions.
- Methodology.
- Known omissions.
- Revision behavior.
- Usage rights and terms.
- Expected rate limits.
- Preferred capture method.
- Source dependencies.

### **SHOULD — Integrate rather than clone**

SpiderFoot, Browsertrix, document parsers, geospatial tools, archive services, and public APIs should normally remain external capability providers. Sourcery’s job is to preserve receipts, normalize outputs, relate them to the investigation, and apply epistemic controls.

### **SHOULD — Offer preflight and dry-run behavior**

Before a large crawl, expensive model call, bulk enrichment, or broad connector run, show:

- Intended scope.
- Estimated records or pages.
- Estimated monetary or compute cost.
- Data that will leave the system.
- Expected output.
- Whether results will remain proposals.

DocumentCloud’s dry-run cost behavior is a good precedent. 

## 10. UX risks to “Complex investigation. Simple interaction.”

### Graph-first design

A graph feels investigative but quickly becomes unreadable, visually overstates weak links, and encourages users to arrange nodes instead of evaluate claims.

**MUST:** Keep the Corkboard as a deliberate hypothesis sandbox. Make graph, timeline, map, table, and document views interchangeable lenses over the same underlying claims and evidence.

### Chat-only design

A universal chat box hides scope, state, accepted conclusions, unresolved conflicts, and prior failed work. Users cannot tell whether the model is recalling durable investigation state or improvising from context.

**MUST:** Natural language can be the command surface, but the investigation itself must have visible durable state.

### Enterprise-dashboard gravity

A broad platform can easily become cards, counters, queue tables, administration panels, and configuration screens. That would violate the Constitution while still looking “professional.”

**MUST:** The main investigation view should answer:

- What do we currently know?
- Why do we believe it?
- What changed?
- What remains uncertain or contested?
- What is worth doing next?

Operations and administration should remain secondary.

### Hidden epistemic state

Progressive disclosure can become an excuse to hide uncertainty or provenance.

**MUST:** Use a consistent drilldown:

> Assessment → claim → evidence relationship → exact anchor → preserved artifact → capture and processing provenance.

The user should not need every layer visible at once, but every layer should be one deliberate step away.

### Agent theater

A scrolling feed of “Agent is thinking… searching… analyzing…” creates noise and anthropomorphic confidence without helping the investigator.

**SHOULD:** Show a compact activity history of:

- What Sourcery did.
- What it found.
- What failed.
- What it skipped.
- What decision it made.
- What needs review.

Do not show performative internal narration.

### Review fatigue

If every read, search, and transformation requires approval, the user will either stop using autonomy or blindly approve everything.

**MUST:** Review should be risk- and argument-sensitive. Public read-only research within approved scope should usually proceed. Scope expansion, sensitive-person enrichment, substantial cost, external communication, deletion, publication, and accepted conclusions should receive proportionate review.

### Inconsistent epistemic language

If “verified,” “evidenced,” “confirmed,” “accepted,” and “published” overlap, users will misunderstand the state.

**MUST:** Use one product-wide vocabulary and show it consistently in Corkboard, Findings, search, agent results, and exports.

### Red-string sensationalism

Red strings are fun and appropriate for tentative hypotheses, but they carry conspiracy-board baggage and can visually reward speculation.

**SHOULD:** Keep them as an optional Corkboard idiom for explicit hypotheses. Do not use them for importance, automated relationships, or accepted knowledge.

### Mixed source and AI content

Generated summaries can look identical to source quotations.

**MUST:** Source content, extracted observations, attributed assertions, analytic claims, and model-generated proposals need visibly distinct treatment without turning every screen into a compliance form.

### Passive-research noise

If Sourcery constantly announces weak new matches, “simple interaction” becomes alert management.

**SHOULD:** Route passive results through novelty, relevance, and consequence thresholds. The primary inbox should contain exceptions and meaningful change, not every execution event.

### The recommended UX center

The primary object should be an **investigation brief**, not a graph or agent transcript. It should contain:

- Current assessment.
- Key claims and their state.
- Strongest supporting and contradicting evidence.
- Coverage and limitations.
- Recent meaningful changes.
- Open questions and promising leads.
- Delegated work and review exceptions.

The personality can come from interaction quality, motion, typography, language, and satisfying transitions. Epistemic status should remain boringly clear.

## 11. Distributed-compute and local-AI considerations

### **MUST — Jefflix remains the authority**

PostgreSQL and authoritative artifact storage should remain centralized on Jefflix initially. Opportunistic workers must never hold the only copy of evidence, accepted knowledge, or checkpoints.

### **MUST — Workers should be transient capability providers**

A worker should advertise:

- CPU, RAM, GPU, VRAM, storage, and supported runtimes.
- Installed tools and versions.
- Security and network class.
- Current load.
- Whether preemption and checkpointing are supported.
- Data locality restrictions.

It should receive a bounded task, retrieve allowed inputs, return content-addressed outputs and receipts, and be replaceable.

### **MUST — Extend the job contract before adopting a cluster system**

The existing Postgres queue already has useful leases, retries, priorities, ownership checks, and idempotency. Before distributed execution, it needs concepts such as:

- Capability requirements.
- Lease heartbeat.
- Cancellation.
- Maximum runtime.
- Resource and cost budget.
- Checkpoint location.
- Preemption policy.
- Input and output hashes.
- Worker identity.
- Tool and environment version.
- Data sensitivity.
- Retry safety.

Checkpoint systems such as HTCondor preserve the last complete checkpoint until a new one has committed successfully; Sourcery should borrow that safety property without necessarily adopting HTCondor. 

### **SHOULD — Do not build a distributed scheduler before a real second worker exists**

Design the task envelope now. Continue using the existing queue locally. Add worker scheduling only when a second trusted machine produces a real workload and failure model.

### **MUST — Plex and other production services outrank research**

Research tasks should be:

- Low priority.
- Preemptible where possible.
- Rate-limited.
- GPU- and CPU-governed.
- Suspended during transcode or defined server load.
- Resumable after interruption.

Interactive user research may receive higher priority than passive work, but neither should threaten production services.

### **SHOULD — Route by task contract, not by “local agent” versus “frontier agent”**

Likely local candidates:

- OCR and document rendering.
- Speech-to-text.
- Embeddings.
- Language detection.
- File classification.
- Named-entity candidate extraction.
- Deduplication candidates.
- Repetitive normalization.
- Basic metadata and image analysis.

Likely frontier-model candidates:

- Open-ended research planning.
- Ambiguous source evaluation.
- Competing-hypothesis development.
- Complex contradiction analysis.
- Nuanced synthesis.
- Difficult entity-resolution review.
- High-value critique.

These are starting hypotheses, not permanent rules. Evaluation should determine routing.

### **MUST — Both local and frontier models remain proposal engines**

Neither deployment location grants epistemic authority. A local model can hallucinate just as confidently; a frontier model can expose sensitive data or overreach.

### **SHOULD — Record model performance by task class**

Routing decisions should use measured:

- Accuracy.
- Citation behavior.
- False merges.
- Contradiction discovery.
- Latency.
- Cost.
- Privacy.
- Failure and abstention rates.

### **MUST — Keep sensitive data locality explicit**

The case policy and task contract should determine whether source text may be transmitted to a remote model. Redaction and selective context assembly should occur before the request, not as an instruction asking the model to ignore sensitive material.

## 12. Safety and ethical risks that can be solved architecturally

Publicly accessible information is not automatically harmless to collect, correlate, or publish. Bellingcat’s standards explicitly distinguish public-interest investigation from disproportionate collection and publication of private details. 

The goal should be **quiet safety defaults plus visible exception review**, not constant workflow ceremony.

### **MUST — Purpose binding**

Every investigation should record its purpose and broad collection scope. Tools should be able to determine whether a proposed action is within that scope.

This is not a legal checkbox. It is a guard against passive research gradually becoming unrelated personal surveillance.

### **MUST — Data sensitivity and person-risk classification**

Sourcery should distinguish at least:

- Public organizations and public officials acting publicly.
- Ordinary private persons.
- Minors and vulnerable people.
- Direct identifiers and contact information.
- Financial, health, intimate, credential, and location data.
- Allegations of criminal or unethical conduct.

This classification can drive retention, display, export, model routing, and review defaults.

### **MUST — No autonomous accusation or publication**

Agents may identify potentially relevant evidence and propose claims. They should not autonomously:

- Label a person criminal or malicious.
- Publish a Finding.
- Contact a subject.
- Post or message externally.
- Expose private identifiers.
- Generate a public dossier.

Consequential publication should include source review, uncertainty review, harm review, and where appropriate a right-to-reply or legal-review checkpoint.

### **MUST — Separate verification from publication**

Something can be sufficiently supported for internal research while still being inappropriate to publish. These are different decisions.

### **MUST — Treat source material as prompt-injection capable**

The existing untrusted-evidence wrapper is good but insufficient once agents can browse, read email, call code tools, or transmit data. Sourcery needs deterministic restrictions on what tainted sessions can access or communicate, not merely instructions to the model. MCP’s current security discussion specifically warns that mixing untrusted content, private data, and external communication creates exfiltration risk. 

### **MUST — Harden acquisition boundaries**

Before general browsing, address:

- Redirect revalidation.
- DNS rebinding.
- Private and link-local network access.
- Cloud metadata endpoints.
- Oversized downloads and decompression bombs.
- Malicious PDFs, archives, HTML, SVG, and media.
- Browser sandbox escape impact.
- Authentication leakage across origins.

### **MUST — Least-privilege tools and credentials**

A tool that searches public records does not need access to private case files. A model synthesizing local documents does not necessarily need open internet access. A worker rendering PDFs does not need connector tokens.

### **MUST — Correction and challenge paths**

Accepted claims and Findings need:

- Supersession.
- Correction.
- Retraction.
- Dispute or challenge.
- Review history.
- Notification of downstream dependent conclusions.

The current Finding recheck work is a good beginning.

### **SHOULD — Export-time privacy protection**

Before sharing or publishing, Sourcery should be able to detect and review:

- Contact details.
- Home addresses.
- Credentials.
- Minors.
- Faces and license plates.
- Sensitive metadata.
- Unnecessary third-party names.
- Hidden PDF or document layers.

### **SHOULD — Record actions and decisions, not personal cognitive surveillance**

Audit who invoked which tool, what data moved, what result was produced, and what decision was made. Do not make invasive reasoning capture a requirement for accountability.

### **SHOULD — Retention and rights metadata**

Source and connector profiles should record usage rights, terms, redistribution limits, and retention considerations. The system can warn or restrict exports without forcing the investigator to administer every source manually.

## 13. Documentation gaps

The Documentation Map is a strong inventory. It should not become a mandate to produce dozens of speculative documents before the model is validated. That would create a second system made of prose that quickly diverges from code. 

### Documents that should be settled before major structural implementation

1. **MUST — Investigation Domain Model and Glossary**  
   Definitions, boundaries, invariants, lifecycle distinctions, and evolutionary mapping from current concepts.

2. **MUST — Evidence, Provenance, Anchoring, Time, and Coverage**  
   These are too interdependent to design independently.

3. **MUST — Claims, Uncertainty, Contradiction, and Investigative Methodology**  
   Include source assertions, analytic claims, competing hypotheses, source quality, assumptions, and assessment changes.

4. **MUST — Autonomous Research, Memory, Action Authority, and Stopping**  
   Planning, task contracts, promotion, passive work, budgets, interruption, and abstention.

5. **MUST — Tool, MCP, Web Capture, and Capability Security Contract**  
   Invocation receipts, trust, authentication, data movement, capture tiers, and connector profiles.

6. **MUST — Investigation UX and Information Architecture**  
   Primary surface, claim/evidence review, progressive disclosure, graph role, agent activity, and exception handling.

7. **MUST — Reference Investigations and Evaluation Rubric**  
   Concrete representative cases that test the whole epistemic and interaction model.

8. **SHOULD — Migration and Compatibility Invariants**  
   What current IDs, artifacts, Findings, links, tests, and external behavior must survive evolution.

### Important missing or underemphasized documentation topics

- **MUST:** Canonical terminology and prohibited overloaded terms.
- **MUST:** Temporal model.
- **MUST:** Evidence-anchor and selector model.
- **MUST:** Source ancestry, dependency, and corroboration model.
- **MUST:** Entity-resolution policy and reversal behavior.
- **MUST:** Threat model for untrusted sources, agents, tools, workers, and connectors.
- **MUST:** Data sensitivity, retention, and export policy.
- **MUST:** Model-invocation provenance.
- **MUST:** Evaluation strategy and reference investigations.
- **SHOULD:** Central-authority and transient-worker contract.
- **SHOULD:** Explicit v2 non-goals and deferred capability boundary.
- **SHOULD:** Document status, owner, supersession relationship, and last validation against implementation.

The ADRs should capture actual decisions after alternatives are examined. They should not become prewritten justifications for whatever Codex happens to implement first.

## 14. The ten highest-value decisions Sourcery should make next

### 1. **MUST — What exactly are artifact, observation, assertion, claim, hypothesis, evidence relationship, and Finding?**

Settle the epistemic grammar and examples. Do not begin generalized knowledge storage until these terms are unambiguous.

### 2. **MUST — How are artifacts, versions, representations, and exact anchors preserved across media?**

Decide how the current Asset/Document/Page model evolves to HTML, APIs, structured data, images, audio, video, and browser archives without weakening PDF provenance.

### 3. **MUST — Are relationships first-class assertions or bare graph edges?**

They should be assertions with qualifiers, evidence, provenance, time, and review; graphs should be projections. Settle this before graph UI or graph storage choices.

### 4. **MUST — How are time, coverage, source ancestry, and source dependency represented?**

This decision determines whether Sourcery can honestly make absence claims, compare changing facts, and assess corroboration.

### 5. **MUST — How does non-destructive entity resolution work?**

Define mentions, candidate matches, positive/negative/unsure decisions, canonical clusters, splits, evidence, and cross-case behavior.

### 6. **MUST — What constitutes durable investigation memory?**

Define which questions, plans, searches, failures, leads, claims, decisions, stop reasons, and artifacts persist independently of chat and model context.

### 7. **MUST — What is the autonomy and promotion contract?**

Define what agents may read, acquire, propose, modify, accept, publish, or communicate; define budgets, standing work, stopping, abstention, and review thresholds.

### 8. **MUST — What is Sourcery’s trusted tool and MCP boundary?**

Define the capability registry, invocation receipt, least-privilege credentials, network policy, source-taint behavior, data-release controls, worker identity, and central Jefflix authority.

### 9. **MUST — What is the primary investigation experience, and what role does the graph play?**

Choose the investigation brief and claim/evidence review flow as the center—or consciously choose something better. Explicitly decide whether Corkboard is a hypothesis space rather than the universal workspace.

### 10. **MUST — Which reference investigations prove the model works, and what remains deliberately out of scope?**

Select a small set that exercises:

- Large document collections.
- Live web research.
- Structured public data.
- Contradictory sources.
- Entity ambiguity.
- Changing facts over time.
- Passive rechecks.
- Sensitive-person safeguards.
- Local/frontier routing.
- Interrupted and resumed work.

Use those cases to decide when broader connectors, multiple agents, distributed workers, graph infrastructure, or additional ontologies have earned their complexity.

---

Sourcery should move forward as **an evidence-centered investigative operating system with agents**, not as an agent framework with evidence features attached afterward.

The existing source, provenance, coverage, Corkboard-review, and durable-job machinery is worth protecting. The reboot succeeds if it generalizes those constraints into a small, durable epistemic grammar—and then makes that rigor feel almost effortless to use.