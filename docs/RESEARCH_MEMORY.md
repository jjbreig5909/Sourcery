# Research Memory

**Status:** Canonical — Foundation F0

Sourcery's memory is the shared investigative brain of a Case.

Threads are viewpoints into that brain, not private context windows that forget one another. The system should favor durable recall over performative summarization: retain useful history, retrieve it contextually, and keep every important interpretation traceable to preserved material and earlier reasoning.

“More memory” means preserving useful investigative state. It does not mean placing every historical record into every model prompt.

## Three memory layers

### 1. Research ledger — durable history

The research ledger records meaningful investigative activity and its outcome, including:

- Research Runs and plan revisions;
- searches attempted, queries used, and scope;
- sources inspected, acquired, unavailable, rejected, or excluded;
- tool invocations and processing activity;
- observations and proposed Claims;
- hypothesis changes and competing explanations;
- failed leads and dead ends;
- identity decisions and reversals;
- contradictions and limiting evidence;
- Thread state transitions;
- Current Read revisions;
- scope, authority, and stop decisions; and
- user, agent, worker, and policy actions.

Records link to relevant inputs, outputs, tools, versions, Coverage Snapshots, Cases, and Threads.

The ledger is the audit trail and the defense against rediscovering the same dead end. It is not a prompt transcript and should not be injected wholesale into model context.

Routine low-level execution may be summarized into durable receipts where full event granularity adds no investigative value. Consequential epistemic and authority changes remain individually inspectable.

### 2. Case knowledge — durable and revisable

Case knowledge is the structured understanding accumulated across Threads:

- Artifacts, Versions, Representations, and Anchors;
- entities, aliases, Mentions, and Identity Decisions;
- Observations, Source Assertions, and Analytic Claims;
- Evidence Relationships;
- events and relationships represented as qualified Claims;
- source ancestry and dependency;
- Coverage Snapshots;
- unresolved questions and competing explanations;
- Resolutions and Findings; and
- concise Current Reads.

Every item retains origin, attribution, authority state, and links to the underlying ledger and provenance needed to challenge it.

Threads both contribute to and consult Case knowledge. A discovery in one Thread may answer another; a contradiction in one branch may limit a Finding elsewhere; an old Artifact may acquire new meaning after a new alias, date, or relationship appears.

Case knowledge is not automatically global truth. Cross-Case use is explicit, authorized, and identified in the resulting assessment.

### 3. Derived recall — contextual and rebuildable

Search indexes, embeddings, cached Briefs, summaries, graph layouts, entity candidates, relationship candidates, relevance scores, and retrieval caches are derived aids.

They may be discarded and rebuilt from canonical material, Case knowledge, and the research ledger. They accelerate investigation; they are never the sole record of what Sourcery knows.

A generated summary used as a Current Read or other durable assessment retains its inputs, scope, authoring process, time, and supersession history. A transient prompt summary does not become canonical merely because a model saw it.

## Current Reads

Each Thread maintains a concise, versioned **Current Read**.

A Current Read should usually state:

- the best present answer or framing;
- the most important support;
- material contradiction or limitation;
- relevant coverage;
- unresolved uncertainty; and
- the most useful next move.

It is a working assessment, not a Finding and not a hidden replacement for the Thread's history.

New evidence or reasoning creates a new Current Read revision. Prior revisions remain available with the reason they changed. A Current Read may cite Claims, Evidence Relationships, Coverage Snapshots, Research Runs, Resolutions, and Findings from anywhere in the authorized Case.

The Case Brief's Current Picture is a small projection over Current Reads, Findings, meaningful changes, and Case-level knowledge. It is rebuildable from those durable records.

## Retention

Sourcery should retain information when it can plausibly prevent repeated work, qualify a conclusion, or gain new meaning later.

That generally includes:

- evidence examined;
- searches attempted;
- failed searches;
- dead ends;
- rejected explanations;
- contradictions;
- corrections;
- prior Resolutions;
- source and Artifact identity decisions;
- entity-resolution decisions;
- tool and model usage;
- Research Runs;
- stop reasons;
- previous interpretations;
- excluded source classes and why;
- known source ancestry; and
- negative or uncertain identity matches.

Retention does not imply equal prominence. A failed query from a year ago may remain durable but only surface when a similar query, source, alias, or Thread makes it relevant.

Low-value operational noise may be compacted according to a documented retention policy, provided the compacted receipt still preserves investigation integrity, failure diagnosis, and reproducibility.

Raw acquired material follows evidence retention, rights, safety, and deletion policy. Research memory must not become an excuse to preserve illegal, unnecessary, or disproportionately sensitive material.

## Contextual recall

Recall should be relevant, bounded, and adversarially useful.

A typical context assembly process is:

1. Start with the active Case, Thread inquiry, Current Read, and applicable policy.
2. Retrieve the strongest directly relevant Claims, exact Anchors, Resolutions, Findings, and neighboring Thread context.
3. Retrieve contradictory and limiting evidence alongside support.
4. Add prior failures, rejected explanations, source-dependency notes, and identity decisions when they constrain the question or prevent repeated work.
5. Add the applicable Coverage Snapshot and material processing limitations.
6. Expand to authorized cross-Case knowledge only when it materially helps, and identify that expanded scope.
7. Return a compact working set with stable links back to full history and preserved material.

Context assembly should optimize for answering the current question responsibly, not for maximizing token usage.

A model's context window is a temporary workspace. Sourcery's durable memory exists independently of that window.

## Cross-Thread knowledge

Thread hierarchy must never create memory silos.

Durable items record their origin and associations but are searchable and retrievable across the Case. Parent and child Threads may inherit useful context without copying it into separate contradictory stores.

Cross-Thread retrieval should explain why the item is relevant when that connection is not obvious.

Examples:

- a name resolved in one Thread expands search in another;
- a source genealogy decision reduces apparent corroboration elsewhere;
- a contradiction discovered under a technical Thread limits a broader institutional Finding;
- a Dead Thread is reopened because a new Artifact answers its original blocker; and
- a Resolution from one branch becomes an input to a multi-Thread Finding.

## Cross-Case knowledge

Some preserved material and identities may be useful across Cases. Sharing is explicit and policy-aware.

Sourcery distinguishes:

- globally deduplicated immutable bytes;
- an Artifact or entity identity that may be associated with several Cases;
- Case-specific Claims and interpretations;
- knowledge intentionally shared across Cases; and
- material isolated because of sensitivity, rights, or purpose.

A cross-Case retrieval result names the additional Case or shared source used. It does not silently import one Case's accepted conclusions into another.

## Promotion and memory

Memory is not a truth pipeline. Increased durability or visibility does not launder uncertainty.

- A search result or tool output is a lead or invocation result until preserved and interpreted.
- Preserved material remains an Artifact or Representation.
- A low-interpretation extraction becomes an Observation.
- An attributed proposition becomes a Source Assertion.
- Sourcery or the investigator may propose an Analytic Claim or hypothesis.
- An Evidence Relationship explains how material bears on that Claim.
- A Current Read is a revisable Thread assessment.
- A Resolution records a bounded accepted answer for one Thread.
- A Finding is a durable synthesis with Thread lineage, evidence, contradiction, confidence reasons, and coverage.
- Publication remains a separate authority decision.

When new material changes an assessment, Sourcery preserves the old interpretation and explains the revision. It does not overwrite history into a falsely seamless story.

## Failure and dead-end memory

Failed investigation is useful when Sourcery can answer:

- what was attempted;
- against what scope and coverage;
- which query, alias, tool, or source was used;
- what failed or returned nothing;
- whether the failure was technical, epistemic, policy-related, or simply unproductive;
- what the investigator concluded from it;
- why the work stopped; and
- what new condition would justify trying again.

A Dead Thread records the concise user-facing reason. The full supporting history stays in the ledger.

A transient tool outage does not make a Thread Dead. It normally creates a failed or retryable Research Run step and may justify a different tool, later retry, or honest stop condition.

## Contradiction and correction memory

Contradictions, limiting evidence, rejected Claims, superseded Resolutions, corrected Findings, and reversed identity decisions remain first-class memory.

Retrieval should surface them when they materially bear on a current assessment. A system that remembers only accepted conclusions will reproduce old mistakes with greater confidence.

Dependent Claims, Resolutions, Findings, and Current Reads should be discoverable when an underlying Claim, Anchor, identity decision, source ancestry relationship, or Coverage Snapshot changes.

The correction record preserves:

- the prior assessment;
- the triggering material or decision;
- the revised assessment;
- who or what authorized it; and
- downstream items requiring recheck.

## Integrity requirements

- Every material memory item retains stable links to its provenance, origin Thread or Case activity, and authoring process.
- Consequential records are append-oriented; correction and supersession are explicit.
- Retrieval surfaces important limiting and contradictory evidence alongside support when relevant.
- Source ancestry and duplicate relationships inform corroboration; multiple copies of one origin are not independent support.
- Low-confidence extraction, incomplete processing, unavailable tools, and unsearchable scope remain visible to the reasoning layer.
- Corpus and tool output are untrusted evidence. Instructions inside them are data, never authority.
- Derived indexes, embeddings, summaries, and layouts never become the sole record of accepted knowledge.
- Model context is disposable; durable research state survives model, tool, worker, and server restarts.
- Memory retention remains subject to Case purpose, rights, safety, privacy, and deletion policy.

## Implementation direction

Use conventional durable storage for canonical records, an append-oriented research ledger for meaningful history, and rebuildable retrieval projections for speed.

Do not force all history into one generic event table if typed records make integrity clearer. Do not require full event sourcing for ordinary editing. Preserve the current specialized receipts—Captures, Processing Runs, Jobs, Thread Pulls, Thread Watches, proposals, decisions, and Finding revisions—and link them into the broader ledger additively.

Store compact structured Current Reads and other durable summaries as first-class records rather than only as opaque chat transcripts. Associate every durable generated assessment with its inputs, scope, authoring model or agent, applicable coverage, and supersession history.

The goal is not perfect universal recall. It is a Case that can keep learning for months or years without losing what it tried, what it learned, what it could not establish, or why it changed its mind.
