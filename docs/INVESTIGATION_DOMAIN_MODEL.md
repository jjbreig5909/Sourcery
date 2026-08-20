# Investigation Domain Model

**Status:** Proposed

Sourcery models an investigation as a living body of evidence and questions, not as a task board. The model must preserve provenance, uncertainty, contradictory evidence, and the reasoning history that led to a conclusion.

## Core objects

### Case

A **Case** is the root boundary for an investigation. It owns its sources, evidence, research history, working knowledge, and outputs. A Case may begin with only a title. It may also begin with questions, hunches, URLs, files, datasets, or any combination.

Case membership is the default research scope. Cross-Case retrieval is allowed where authorized, but must name the additional Cases used.

### Section

A **Section** is optional, non-epistemic organization within a Case. It can group Threads for human orientation, but it never changes what is true, what evidence supports, or what the system may retrieve. Sections should be cheap to create, move, and ignore.

### Thread

A **Thread** is Sourcery's core unit of inquiry: a question, hunch, relationship, discrepancy, or line of investigation worth following. It begins in natural language and carries a concise **Current Read**, material evidence and limitations, history, and suggested next work.

Threads may nest arbitrarily to express a decomposition of an inquiry. They may also cross-link to any other Thread. Nesting is organization, not causation or proof; cross-links must name their relationship.

Every Thread belongs to one Case. It can reference evidence, entities, dates, hypotheses, other Threads, Resolutions, and Findings.

### Thread state

The state expresses the condition of the inquiry, not a generic workflow stage.

| State | Meaning |
| --- | --- |
| **Active** | Sourcery can continue useful research now. |
| **Waiting** | Sourcery cannot responsibly continue until the user supplies something: a decision, access, source, clarification, or authorization. |
| **Resolved** | The Thread has reached a supportable answer or bounded conclusion. |
| **Dead** | The Thread is not worth pursuing under current evidence or scope. |

`Waiting` is deliberately narrow: it means the user owes Sourcery something. It must not mean “background work is running,” “the answer is uncertain,” or “the agent has not tried enough.”

A Dead Thread requires a succinct reason and retains its history. It may be reopened when new evidence, a materially changed scope, or a better question warrants it.

### Resolution

Every Resolved Thread has a **Resolution**: a concise, traceable statement of what the inquiry established, what remains uncertain, and why it was resolved. A Resolution is not automatically a Finding and does not need to be public-facing prose.

### Finding

A **Finding** is an optional durable synthesis worth preserving beyond one Thread. It can draw from multiple Threads and must preserve that lineage. A Finding states its assessment, cited evidence, counterevidence, coverage limitations, and relevant inferences separately.

Findings are never a substitute for underlying evidence or Thread history. Their narrative is useful; their citations and lineage make it trustworthy and revisable.

## Relationships and invariants

- Evidence, sources, captures, assets, passages, and citations retain the provenance model established by the product constitution.
- A Thread can contain hypotheses and interpretations, but neither becomes established evidence merely by appearing in a Current Read or Resolution.
- A Resolution and a Finding must link back to the relevant Thread(s) and evidence.
- Contradictions, failed searches, limiting evidence, and abandoned hypotheses remain part of the Case record.
- A Thread tree is a helpful view, not the sole data structure. Parent/child relationships and cross-links are distinct, typed relationships.
- State transitions are append-only history. Current state is a projection over that history.
- A Case may have no Sections, no Findings, or no initial question. It must always have a title and stable identity.

## Case orientation

When a Case is created, Sourcery performs a bounded orientation pass. It may inspect supplied material, identify the apparent scope, propose initial Threads, report coverage constraints, and ask only genuinely necessary questions. It must not present orientation observations as conclusions.

Orientation creates a starting map, not an intake ceremony. It should leave the user with a small set of useful Thread proposals and an honest statement of what Sourcery does and does not yet know.

## Implementation direction

Treat Case, Thread, Resolution, Finding, Section, evidence references, and relationship history as durable first-class records. Views, summaries, search indexes, embeddings, and graph layouts are derived and rebuildable.

The minimum useful Thread record includes stable identity; Case; optional parent; state and state rationale; original prompt; Current Read; material evidence and limitations; relationships; created/updated timestamps; and an append-only research log. A Finding additionally records its contributing Threads. This supports a simple interface without sacrificing auditability or future automation.
