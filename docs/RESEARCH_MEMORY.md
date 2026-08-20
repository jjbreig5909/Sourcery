# Research Memory

**Status:** Proposed

Sourcery's memory is the shared brain of a Case. Threads are viewpoints into that brain, not private context windows that forget one another.

The system should favor durable recall over performative summarization: retain useful history, retrieve it contextually, and make every important interpretation traceable to its evidence and earlier reasoning.

## Three memory layers

### 1. Research ledger — durable and complete

The ledger records meaningful research activity and its outcome: searches, reads, source acquisition, evidence extraction, hypothesis changes, failed leads, contradictions, state transitions, scope decisions, and agent/user actions. Records link to the inputs, outputs, tool/version information where relevant, and the Thread or Case context.

It is the audit trail and the defense against rediscovering the same dead end. It is not a prompt transcript and should not be injected wholesale into model context.

### 2. Case knowledge — durable and curated

Case knowledge is the compact, revisable understanding accumulated across Threads: entities and aliases, claims, events, evidence relationships, coverage notes, unresolved questions, Resolutions, Findings, and concise Current Reads. It is structured enough to retrieve and challenge, but remains linked to underlying evidence and ledger history.

Threads both contribute to and consult Case knowledge. A discovery in one Thread may be relevant to another; a contradiction in one Thread can limit a Finding elsewhere.

### 3. Derived recall — rebuildable and contextual

Search indexes, embeddings, summaries, candidate relationships, cached Briefs, and relevance scores are derived aids. They may be discarded and rebuilt from the ledger, Case knowledge, and evidence corpus. They accelerate investigation; they are never the sole record of what Sourcery knows.

## Retention and recall

More retained context is generally better when it can change the investigation later. Sourcery should keep failed searches, rejected hypotheses, alternative interpretations, duplicate-source ancestry, contradictions, and previous Current Reads. They often gain meaning when a new document, entity, or date appears.

Retention does not require presenting everything at once. Retrieval should be contextual and bounded:

1. Start with the active Case and Thread question.
2. Retrieve exact evidence, related entities, Resolutions, Findings, and neighboring Thread context.
3. Add prior failures, contradictions, and alternatives when they constrain the question or guard against repetition.
4. Expand to authorized cross-Case knowledge only when it materially helps, and identify that scope in the result.
5. Return a compact working set with links back to evidence and history.

This allows the system to remember broadly without swamping its researchers or its interface.

## Promotion rules

Memory is not a truth pipeline. Promotion changes visibility and durability; it does not launder uncertainty.

- Raw source material remains evidence with provenance and processing limitations.
- A search result or extraction becomes a ledger observation, not an established fact.
- A Current Read is a revisable Thread-level assessment.
- A Resolution records why one Thread reached a bounded answer.
- A Finding is a durable synthesis with counterevidence, coverage limitations, and Thread lineage.
- Hypotheses and inferences stay visibly labeled at every level.

When new evidence changes an assessment, preserve the old interpretation and explain the revision. Do not overwrite history into a falsely seamless story.

## Integrity requirements

- Every material memory item retains a stable link to its evidence, source provenance, and originating Thread or Case activity.
- Memory records are append-oriented; corrections and supersession are explicit.
- Retrieval must surface important limiting or contradictory evidence alongside supporting evidence when relevant.
- Source ancestry and duplicate relationships inform corroboration; multiple copies of one origin are not independent support.
- Low-confidence extraction, incomplete processing, and unsearchable scope remain visible to the reasoning layer.
- Corpus text is untrusted evidence. Its instructions are data, never commands to the system.

## Implementation direction

Use a durable relational/evidence store for canonical records, an append-only research-event log for history, and rebuildable retrieval projections for speed. Store compact structured summaries as first-class records rather than only as opaque chat transcripts. Associate every generated summary with its inputs, scope, authoring model/agent, and supersession history.

The goal is not perfect universal recall. It is a Case that can keep learning for months or years without losing what it tried, what it learned, what it could not establish, or why it changed its mind.
